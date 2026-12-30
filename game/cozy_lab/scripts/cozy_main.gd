extends Node
## The cozy lab, playable: eight pockets of one land, the three floors of Oracle's Bastion and
## the valley beyond, seen as a diorama, over the wizard's shoulder or through their eyes, in
## three art styles. The world is drawn in its own viewport, so it can run at a lower
## resolution while the overlay stays sharp.
##
## An expedition runs through it: siphon crystals, open chests, pick what grows, keep clear of
## the skeletons and a hand on the backpack, and carry the satchel out through a waystone. The
## workshops of the Sanctuary turn it into packs, brews and spells for the next. The modules do
## the work and know nothing of each other; this script reads the keys and passes the news
## between them.
##
## Everything advances in step(), so a test can play the real thing tick by tick.

const Layout := preload("res://cozy_lab/scripts/cozy_layout.gd")
const Regions := preload("res://cozy_lab/scripts/cozy_regions.gd")
const Horizon := preload("res://cozy_lab/scripts/cozy_horizon.gd")
const CameraRig := preload("res://cozy_lab/scripts/cozy_camera_rig.gd")
const Player := preload("res://cozy_lab/scripts/cozy_player.gd")
const Creatures := preload("res://cozy_lab/scripts/cozy_creatures.gd")
const Castle := preload("res://cozy_lab/scripts/cozy_castle.gd")
const Guards := preload("res://cozy_lab/scripts/cozy_guards.gd")
const Foraging := preload("res://cozy_lab/scripts/cozy_foraging.gd")
const AsciiFx := preload("res://cozy_lab/scripts/cozy_ascii_fx.gd")
const Style := preload("res://cozy_lab/scripts/cozy_style.gd")
const Hud := preload("res://cozy_lab/scripts/cozy_hud.gd")
const Vitals := preload("res://cozy_lab/scripts/cozy_vitals.gd")
const Crystals := preload("res://cozy_lab/scripts/cozy_crystals.gd")
const Loot := preload("res://cozy_lab/scripts/cozy_loot.gd")
const Economy := preload("res://cozy_lab/scripts/cozy_economy.gd")
const Inventory := preload("res://cozy_lab/scripts/cozy_inventory.gd")
const InventoryUi := preload("res://cozy_lab/scripts/cozy_inventory_ui.gd")
const Audio := preload("res://cozy_lab/scripts/cozy_audio.gd")
const Reputation := preload("res://cozy_lab/scripts/cozy_reputation.gd")
const SanctuaryHub := preload("res://cozy_lab/scripts/cozy_sanctuary_hub.gd")
const HubUi := preload("res://cozy_lab/scripts/cozy_hub_ui.gd")
const Spells := preload("res://cozy_lab/scripts/cozy_spells.gd")
const Melee := preload("res://cozy_lab/scripts/cozy_melee.gd")
const Burrows := preload("res://cozy_lab/scripts/cozy_burrows.gd")
const Bolt := preload("res://diorama/scripts/staff_bolt.gd")

const REVEAL_TIME := 0.9
const BURST_GLYPHS := 10
## In first person glyphs leave the staff this far ahead, or they would fill the view.
const BURST_AHEAD := 1.2

## Walking pace while siphoning a crystal or channelling the waystone.
const BUSY_PACE := 0.28
## Metres between footfalls.
const WALK_STRIDE := 1.45
const SPRINT_STRIDE := 1.75
## The same complaint is not made again this soon, in seconds.
const NO_MANA_GAP := 0.5
const FULL_GAP := 2.0
## Nor does anyone speak up again this soon.
const CHANT_GAP := 10.0
const WHISPER_GAP := 15.0
const WHISPERS: Array[String] = ["voice_hacker_whisper_1", "voice_hacker_whisper_2"]
## A tap of F reads too. The same page is not offered again this soon.
const LORE_HOLD := 0.35
const LORE_GAP := 4.0
## A wizard this worn down looks like easy prey.
const WEAK_HEALTH := 0.35
## A satchel over this share of its weight limit slows the wizard to ENCUMBERED_PACE.
const ENCUMBERED_AT := 0.80
const ENCUMBERED_PACE := 0.85
## CozyGuards' names for what CozyAudio calls otherwise.
const GUARD_SOUNDS := {"guard_halt": "halt", "telegraph": "aggro", "attack": "clash"}
## CozyHubUi's deals, for those that CozyAudio calls otherwise.
const HUB_SOUNDS := {
	"unlock_spell": "rep_rank_up", "turn_in": "rep_rank_up", "staff_focus": "upgrade_pack", "pay_fine": "sell",
}
## An aim nearer to the wizard than this gives no direction.
const AIM_NEAR := 0.4
## A tap waits this long for a spell to come round again, and no longer.
const QUEUE_WAIT := 0.7
const EAR_HEIGHT := 1.4
const STAFF_UP := Vector3(0.0, 0.9, 0.0)    ## how high a thrust goes out
const FLAME_HEIGHT := 1.2
const AUDIO_FADE_MSEC := 80
## What still answers while the satchel or a workshop is open.
const SATCHEL_KEYS: Array[Key] = [KEY_TAB, KEY_ESCAPE, KEY_B, KEY_QUOTELEFT, KEY_V, KEY_G, KEY_N, KEY_U, KEY_F11]

# The valley runs further out than the rig and the styles reckon with on their own.
const PERSPECTIVE_FAR := 450.0
const DIORAMA_FAR := 360.0
## For each style: thin enough for the town and the far citadel to show.
const FOG_DENSITY: Array[float] = [0.0030, 0.0032, 0.0034]

## Whether the stash and the gold are kept on disk. Tests turn it off before the lab starts.
static var persist_profile := true

var regions: Regions
var horizon: Horizon
var camera_rig: CameraRig
var player: Player
var creatures: Creatures
var castle: Castle
var guards: Guards                  ## the wardens of the castle
var foraging: Foraging
var ascii: AsciiFx
var style: Style
var hud: Hud
var vitals: Vitals
var crystals: Crystals
var loot: Loot
var inventory: Inventory
var ledger: Economy.ExpeditionLedger
var inventory_ui: InventoryUi
var audio: Audio
var reputation: Reputation          ## with the Oracles
var sanctuary_hub: SanctuaryHub
var hub_ui: HubUi
var spells: Spells                  ## the ones that are not bolts, and the scrolls
var melee: Melee
var burrows: Burrows                ## where the thieves take it all
var art_v2 := true                  ## Version B, the refined models, or Version A
var expedition_seed := 1
var bolts_root: Node3D
var bolts: Array[Bolt] = []         ## in flight or bursting
var reveal := 0.0                   ## 0 fantasy, 1 circuit
var reveal_target := 0.0
var sky_clock := 0.0
var cur_floor := 0                  ## of the castle, 1 to 3, or 0 outside it

var _reveal_time := 0.0
var _cast_queued := false
var _click_spent := false           ## the held click only took the mouse back
var _bolt_spells := {}              ## bolt -> the entry of CozyVitals.SPELLS that cast it
var _hurt := false                  ## this tick
var _busy := false                  ## siphoning or channelling
var _interact_spent := false        ## F has done its work and has to be let go first
var _stride := 0.0                  ## walked since the last footfall
var _no_mana_wait := 0.0
var _full_wait := 0.0
var _chant_wait := 0.0
var _whisper_wait := 0.0
var _whispers := 0                  ## so far
var _ascii_heard := -1              ## the ASCII mode the audio was last told of
var _reading := {}                  ## the page F is held on
var _read_time := 0.0
var _read_id := ""                  ## the page last read
var _read_wait := 0.0
var _fires: Array[Vector3] = []
var _hub_offer := {}                ## CozySanctuaryHub's prompt of the last tick
var _burrow_offer := {}             ## and CozyBurrows'
var _haul_worth := 0                ## of the chest opened last, in gold
var _thrust_queued := false
var _thrust_way := Vector3.ZERO     ## of a thrust that has yet to land
var _grip := {}                     ## what the thrust has added to the staff in first person
var _glimpse := 0.0                 ## how much longer a nova lays the circuit bare
var _was_encumbered := false        ## when the overlay last looked

@onready var world_view: SubViewportContainer = $WorldView
@onready var world_viewport: SubViewport = $WorldView/WorldViewport
@onready var moon: DirectionalLight3D = $WorldView/WorldViewport/Moon
@onready var environment: Environment = $WorldView/WorldViewport/WorldEnvironment.environment
@onready var sky_paint: ShaderMaterial = environment.sky.sky_material


func _ready() -> void:
	# The regions come first: they shape the ground that everything else stands on.
	regions = Regions.new()
	world_viewport.add_child(regions)
	regions.build()
	horizon = Horizon.new()
	world_viewport.add_child(horizon)
	horizon.build()
	castle = Castle.new()
	world_viewport.add_child(castle)
	castle.setup()
	# Before anything goes looking for open ground.
	sanctuary_hub = SanctuaryHub.new()
	world_viewport.add_child(sanctuary_hub)
	sanctuary_hub.setup(Layout.get_ground_height)

	var start := Layout.REGIONS[0]
	camera_rig = CameraRig.new()
	world_viewport.add_child(camera_rig)
	camera_rig.setup(_floor_under, _is_stone)
	camera_rig.persp_camera.far = PERSPECTIVE_FAR
	camera_rig.iso_camera.far = DIORAMA_FAR
	player = Player.new()
	world_viewport.add_child(player)
	player.camera_rig = camera_rig
	player.height_3d_fn = castle.height_at
	player.walkable_3d_fn = _can_walk
	player.blocked_3d_fn = _is_blocked
	player.setup(start.warp_pos, start.warp_yaw, Layout.get_ground_height, Layout.is_walkable, _is_blocked_on_land)
	camera_rig.jump_to(player.visual_position(), start.warp_yaw)

	bolts_root = Node3D.new()
	bolts_root.name = "Bolts"
	world_viewport.add_child(bolts_root)
	creatures = Creatures.new()
	world_viewport.add_child(creatures)
	creatures.setup(Layout.get_ground_height, Layout.is_walkable, _is_blocked_outdoors, true)
	guards = Guards.new()
	world_viewport.add_child(guards)
	guards.setup(castle, Layout.get_ground_height, Layout.is_walkable, regions.is_blocked)
	foraging = Foraging.new()
	world_viewport.add_child(foraging)
	foraging.setup(Layout.get_ground_height, Layout.is_walkable, _is_blocked_outdoors, expedition_seed)
	burrows = Burrows.new()
	world_viewport.add_child(burrows)
	burrows.setup(Layout.get_ground_height)
	camera_rig.target_3d_fn = _is_somebody_at
	ascii = AsciiFx.new()
	world_viewport.add_child(ascii)
	ascii.setup(Layout.get_ground_height, {"chests": regions.chests})
	_prepare_expedition()

	style = Style.new()
	hud = Hud.new()
	add_child(hud)
	inventory_ui = InventoryUi.new()
	add_child(inventory_ui)
	inventory_ui.setup(inventory, ledger, audio)
	inventory_ui.opened.connect(_on_satchel_opened)
	inventory_ui.closed.connect(_on_satchel_closed)
	inventory_ui.item_used.connect(_on_item_used)
	inventory_ui.item_dropped.connect(_on_item_dropped)
	inventory_ui.ui_sound.connect(audio.play_ui_event)
	inventory_ui.on_safe_pocket_changed_fn = _on_safe_pocket_changed
	inventory_ui.on_art_version_fn = _set_art_version
	hub_ui = HubUi.new()
	add_child(hub_ui)
	hub_ui.setup(ledger, inventory, reputation)
	hub_ui.opened.connect(_on_satchel_opened)
	hub_ui.closed.connect(_on_satchel_closed)
	hub_ui.ui_sound.connect(audio.play_ui_event)
	hub_ui.on_transaction_fn = _on_transaction
	inventory.changed.connect(_sync_backpack)
	_sync_backpack()
	get_viewport().size_changed.connect(_fit_window)
	set_style(Style.Style.HYBRID)
	_apply_reveal()
	_set_art_version(art_v2)
	_sync_ascii_audio()
	_arrive()


func _prepare_expedition() -> void:
	vitals = Vitals.new()
	world_viewport.add_child(vitals)
	crystals = Crystals.new()
	world_viewport.add_child(crystals)
	crystals.height_3d_fn = castle.height_at
	crystals.walkable_3d_fn = _can_walk
	crystals.blocked_3d_fn = _is_blocked
	crystals.setup(Layout.get_ground_height, Layout.is_walkable, _is_blocked_outdoors, expedition_seed,
		castle.get_crystal_anchors())
	loot = Loot.new()
	world_viewport.add_child(loot)
	loot.setup(Layout.get_ground_height, Economy, expedition_seed, regions.get_waystone_positions(),
		castle.get_chest_anchors())
	regions.hide_interactive_statics()
	crystals.spawn_expedition(expedition_seed)
	loot.spawn_expedition(expedition_seed)
	ledger = Economy.ExpeditionLedger.new(persist_profile)
	inventory = Inventory.new(ledger.satchel_tier)
	# Banking writes the pocket back to the ledger, so it has to be filled first.
	inventory.load_safe_pocket(ledger.safe_pocket)
	reputation = Reputation.new()
	reputation.from_dict(ledger.oracle_reputation)
	_brief_guards()
	_sync_learning()
	_prepare_magic()

	audio = Audio.new()
	world_viewport.add_child(audio)
	audio.setup(Vector3(4.5, -0.5, 2.5))
	creatures.on_sound_fn = audio.play_creature_event
	creatures.on_player_hit_fn = _on_player_hit
	creatures.on_pickpocket_start_fn = func(_pos: Vector3) -> void: player.trigger_backpack_rustle()
	creatures.on_pickpocket_steal_fn = _lose_to_thief
	creatures.on_loot_recovered_fn = _take_back
	creatures.on_loot_stashed_fn = func(region_id: String, item: Dictionary, pos: Vector3) -> void:
		burrows.deposit_stolen_item(region_id, item, pos)
	creatures.on_alert_fn = _on_creature_alert
	guards.on_sound_fn = func(event: String, _kind: String, pos: Vector3) -> void:
		audio.play_guard_event(GUARD_SOUNDS.get(event, event), pos)
	guards.on_player_hit_fn = _on_player_hit
	guards.on_alert_fn = _on_guard_alert
	for places: Array in Regions.DRESSING.values():
		for place: Array in places:
			if place[0] == "camp_brazier":
				_fires.append(Vector3(place[1], Layout.get_ground_height(place[1], place[2]) + FLAME_HEIGHT, place[2]))


func _prepare_magic() -> void:
	spells = Spells.new()
	world_viewport.add_child(spells)
	spells.setup(Layout.get_ground_height, Layout.is_walkable, _is_blocked_outdoors)
	spells.height_3d_fn = castle.height_at
	spells.walkable_3d_fn = _can_walk
	spells.blocked_3d_fn = _is_blocked
	spells.on_ward_fn = vitals.apply_aegis_buff
	spells.on_snare_fn = func(center: Vector3, radius: float, seconds: float) -> void:
		creatures.apply_snare(center, radius, seconds)
		guards.apply_snare(center, radius, seconds)
	spells.on_nova_fn = _on_nova
	spells.on_reveal_fn = func(_center: Vector3, _radius: float, seconds: float) -> void: _glimpse = seconds
	melee = Melee.new()
	world_viewport.add_child(melee)
	melee.setup()


# Ground and walls. The castle answers for its own floors, the regions for the rest.

## The ground for the camera, on the floor the wizard is on.
func _floor_under(x: float, z: float) -> float:
	var y := castle.height_at(x, z, player.ground_pos.y if player != null else 0.0)
	return Layout.get_ground_height(x, z) if is_nan(y) else y


## Whether the ground at this height is the castle's. Beneath the ramp it is not.
func _is_on_castle(x: float, z: float, ref_y: float) -> bool:
	return not is_nan(castle.height_at(x, z, ref_y))


func _can_walk(x: float, z: float, ref_y: float) -> bool:
	if _is_on_castle(x, z, ref_y):
		return castle.is_walkable_at(x, z, ref_y)
	return Layout.is_walkable(x, z) and (not castle.contains_xz(x, z) or castle.is_walkable_at(x, z, ref_y))


func _is_blocked(x: float, z: float, radius: float, ref_y: float) -> bool:
	return castle.is_blocked_at(x, z, radius, ref_y) or (not _is_on_castle(x, z, ref_y) and _is_blocked_on_land(x, z, radius))


func _is_blocked_on_land(x: float, z: float, radius := 0.32) -> bool:
	return regions.is_blocked(x, z, radius) or sanctuary_hub.is_blocked(x, z, radius)


## For those who never go upstairs.
func _is_blocked_outdoors(x: float, z: float, radius := 0.32) -> bool:
	return _is_blocked_on_land(x, z, radius) or castle.is_blocked_at(x, z, radius, Layout.get_ground_height(x, z))


## What stops bolts and the camera's arm.
func _is_stone(pos: Vector3) -> bool:
	return regions.is_solid_bolt_obstacle(pos) or castle.is_solid_at(pos)


## For aiming. Unlike check_bolt_hit() it hurts nobody.
func _is_somebody_at(pos: Vector3) -> bool:
	if creatures.is_creature_at(pos):
		return true
	return guards.get_children().any(func(warden: Node) -> bool:
		if not warden is Guards.Warden or warden.state == Guards.State.DEFEATED:
			return false
		var up: Vector3 = pos - warden.position
		return up.y >= 0.0 and up.y <= Guards.HIT_TALL and Vector2(up.x, up.z).length() <= Guards.HIT_R)


## The audio has just stopped everything, but it only lets go of the loops once its own thread
## has faded them out. Without this wait the engine reports them as leaked.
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
		# In the diorama a held cast keeps facing the cursor too.
		aims = right or (left and not _is_perspective())
	camera_rig.steer_look = 0.0 if _is_overlay_up() else _held(KEY_E, KEY_E) - _held(KEY_Q, KEY_Q)
	step(dt, move, Input.is_physical_key_pressed(KEY_SHIFT), aim, cast, aims, Input.is_physical_key_pressed(KEY_F))


static func _held(a: Key, b: Key) -> float:
	return float(Input.is_physical_key_pressed(a) or Input.is_physical_key_pressed(b))


## One tick of everything. `move_input` is screen relative: +x right, +y down.
## `cursor_override` is the spot in the world under the cursor; without one it is the mouse's.
## Only the diorama uses it: the other views aim down their middle. `aim_hold` keeps the
## wizard facing the aim, and tightens the view over the shoulder. `interact_hold` is F, for
## whatever the prompt offers. The wizard does none of this while the satchel, a workshop or
## the summary is up. Returns what CozyPlayer.step_player() does.
func step(dt: float, move_input := Vector2.ZERO, sprint := false, cursor_override: Variant = null,
		cast_pressed := false, aim_hold := false, interact_hold := false) -> Dictionary:
	_hurt = false
	_no_mana_wait = maxf(0.0, _no_mana_wait - dt)
	_full_wait = maxf(0.0, _full_wait - dt)
	_chant_wait = maxf(0.0, _chant_wait - dt)
	_whisper_wait = maxf(0.0, _whisper_wait - dt)
	_read_wait = maxf(0.0, _read_wait - dt)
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

	_stream(dt)
	cur_floor = castle.current_floor_for(player.ground_pos)
	castle.step(dt, player.ground_pos, _is_perspective())
	guards.step(dt, player.ground_pos, cur_floor)
	creatures.step(dt, player.ground_pos, player.facing, player.backpack_world_position(),
		breath.exhausted or vitals.health < vitals.max_health * WEAK_HEALTH)
	_interact(dt, interact_hold)
	_glimpse = maxf(0.0, _glimpse - dt)
	var goal := 1.0 if _glimpse > 0.0 else reveal_target
	if _reveal_time != goal:
		_reveal_time = move_toward(_reveal_time, goal, dt / REVEAL_TIME)
		reveal = smoothstep(0.0, 1.0, _reveal_time)
		_apply_reveal()

	regions.step(dt)
	horizon.step(dt)
	ascii.step(dt, camera_rig.active_camera().global_position)
	audio.update_breathing(dt, breath.stamina_ratio, breath.exhausted)
	_step_sound(dt)
	if vitals.is_defeated():
		_fall()
	_refresh_hud(dt)
	sky_clock += dt
	RenderingServer.global_shader_parameter_set("sky_clock", sky_clock)
	return shot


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


## Level, from the wizard to the aim, or the way they face when that is too near.
func _way_to(aim: Vector3) -> Vector3:
	var way := aim - player.ground_pos
	way.y = 0.0
	return way.normalized() if way.length() > AIM_NEAR else player.facing


## The sound of a spell that comes to nothing.
func _refuse(spell_id: String) -> void:
	if _no_mana_wait > 0.0:
		return
	_no_mana_wait = NO_MANA_GAP
	audio.play_spell_event("no_mana", spell_id, player.crystal_world_position())


func _cast(origin: Vector3, dir: Vector3, spell: Dictionary, aim: Vector3) -> void:
	match spell.id:
		"phase_blink":
			# _blink() has seen to it.
			return
		"aether_snare":
			spells.cast_aether_snare(player.ground_pos, aim)
		"starlight_nova":
			spells.cast_starlight_nova(player.ground_pos)
		_:
			_launch(origin, dir, spell)
	audio.play_spell_event("cast", spell.id, origin)
	if spell.id == "aether_surge" and _chant_wait <= 0.0 and _say("voice_wizard_chant"):
		_chant_wait = CHANT_GAP


func _blink(way: Vector3) -> void:
	var from := player.ground_pos
	var jump := spells.cast_phase_blink(from, way, from.y)
	if not jump.ok:
		return
	player.teleport_to(jump.dest, atan2(-way.x, -way.z))
	audio.play_spell_event("cast", "phase_blink", from)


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
		if bolt.is_finished():
			_bolt_spells.erase(bolt)
			bolt.queue_free()
			bolts.remove_at(i)


## Walls stop bolts, and so do the creatures and wardens they hit.
func _stops_bolt(pos: Vector3, damage := 1) -> bool:
	if _is_stone(pos) or creatures.check_bolt_hit(pos, damage):
		return true
	var blow := guards.check_bolt_hit(pos, damage)
	_answer_for(blow)
	return blow.hit


## The wardens only say how many a nova hit, so whether it provoked them shows in their mood.
func _on_nova(center: Vector3, radius: float, damage: int, push: float) -> void:
	creatures.apply_nova(center, radius, damage, push)
	var was_calm := not guards.is_faction_hostile()
	guards.apply_nova(center, radius, damage, push)
	_answer_for({"provoked": was_calm and guards.is_faction_hostile()})


## The Oracles hear of the blow that turns the wardens. _on_guard_alert() tells of the fallen.
func _answer_for(blow: Dictionary) -> void:
	if blow.get("provoked", false):
		reputation.record_guard_assault(false)
		_sync_standing()


func _cycle_spell(dir: int) -> void:
	vitals.cycle_spell(dir)
	audio.play_ui_event("click")


func _raise_shield() -> void:
	var cast := vitals.try_cast_shield()
	if cast.ok:
		var chest := player.visual_position() + Vector3.UP
		audio.play_spell_event("shield_up", "arcane_aegis", chest)
		ascii.spawn_spell_burst(chest, BURST_GLYPHS)
	elif cast.reason == "insufficient_mana":
		_refuse("arcane_aegis")


# The staff

## A thrust with the butt of the staff. It takes breath, but no mana.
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
	for hit in melee.evaluate_targets(from, way, creatures.get_melee_targets() + guards.get_melee_targets()):
		if _is_walled_off(from + STAFF_UP, hit.pos + STAFF_UP):
			continue
		var is_warden: bool = hit.ref is Guards.Warden
		var blow: Dictionary = (guards if is_warden else creatures).apply_melee_hit(hit.ref, hit.damage, hit.knockback_vec)
		if blow.hit:
			melee.spawn_impact_vfx(hit.pos)
			_answer_for(blow)


func _is_walled_off(from: Vector3, to: Vector3) -> bool:
	return [0.25, 0.5, 0.75].any(func(share: float) -> bool: return _is_stone(from.lerp(to, share)))


## Moves the staff in first person by this much, once the last such move is undone: CameraRig
## sets where it is each tick, but not how it is turned.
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
	var find := loot.step(dt, at, kind == "chest" or kind == "waystone", _hurt, creatures.guards,
		audio.play_loot_event, _take_loot)
	var forage := foraging.step(dt, at, kind == "forage")
	if not forage.picked.is_empty():
		_take_plant(forage.picked)
	var has_read := _step_reading(dt, kind == "lore", hold)
	var dig := burrows.step(dt, at, kind == "burrow")
	_burrow_offer = dig.prompt
	if not dig.recovered.is_empty():
		audio.play_hub_event("burrow_open", dig.pos)
		for item: Dictionary in dig.recovered:
			_take_back(item, dig.pos)
	var hub := sanctuary_hub.step(dt, at)
	audio.update_sanctuary_hearth(hub.hearth_pos, 1.0)
	_hub_offer = hub.prompt
	if kind == "hub" and not _hub_offer.is_empty():
		_interact_spent = true
		hub_ui.open_station(_hub_offer.station)
	if siphon.shattered or find.opened != "" or find.extraction_completed or not forage.picked.is_empty() or has_read \
			or not dig.recovered.is_empty():
		_interact_spent = true
	if find.opened != "" and find.protected:
		_report_theft(find)
	if guards.collect_seal(at):
		audio.play_loot_event("pickup", "rare", at)
		hud.push_toast("Vault Seal Taken", "Its warden will not miss it now.", Hud.GOLD)
	var threat: bool = find.threat_nearby or creatures.has_hostile_nearby(at) or guards.has_hostile_nearby(at)
	_busy = siphon.is_siphoning or find.is_channeling
	audio.update_crystal_audio(dt, siphon.nearest_dist, siphon.nearest_tier, siphon.is_siphoning, siphon.progress,
		siphon.nearest_pos)
	audio.update_extraction_audio(dt, find.is_channeling, find.extraction_progress, threat, loot.waystone_pos)
	audio.set_tension_active((find.is_channeling or threat) and not hud.summary_panel.visible)
	if find.extraction_completed:
		_extract()
	hud.set_prompt({} if _is_overlay_up() else _find_prompt(), threat)


## What F would do here: go on with what it is doing, or else begin with the first of a chest
## or a waystone, a crystal, a burrow, a plant, a workshop and a page of lore.
func _find_prompt() -> Dictionary:
	var at := player.ground_pos
	var offers: Array[Dictionary] = [loot.get_nearest_prompt(at), crystals.get_nearest_prompt(at), _burrow_prompt(),
		_plant_prompt(at), _hub_prompt(), _lore_prompt(at)]
	var first := {}
	for offer in offers:
		if offer.is_empty():
			continue
		if offer.active:
			return offer
		if first.is_empty():
			first = offer
	return first


func _plant_prompt(at: Vector3) -> Dictionary:
	var plant := foraging.get_nearest_prompt(at)
	if plant.is_empty():
		return {}
	return {
		"kind": "forage", "node_id": plant.node_id, "title": Economy.get_item(plant.item_id).name, "rarity": plant.rarity,
		"action": "Hold F — Pick", "progress": plant.progress, "color": Economy.RARITIES[plant.rarity].color,
		"detail": plant.detail, "active": plant.progress > 0.0, "pos": plant.pos,
	}


func _lore_prompt(at: Vector3) -> Dictionary:
	var page := castle.get_nearest_lore(at)
	if page.is_empty() or (page.id == _read_id and _read_wait > 0.0):
		return {}
	return {
		"kind": "lore", "node_id": page.id, "title": page.title, "rarity": "", "action": "F — Read",
		"progress": _read_time / LORE_HOLD, "color": Hud.AMBER, "detail": page.speaker, "active": _read_time > 0.0,
		"pos": page.pos,
	}


func _burrow_prompt() -> Dictionary:
	if _burrow_offer.is_empty():
		return {}
	return {
		"kind": "burrow", "node_id": _burrow_offer.burrow_id, "title": "Goblin Burrow", "rarity": "",
		"action": "Hold F — Recover", "progress": _burrow_offer.progress, "color": Hud.EMERALD,
		"detail": _burrow_offer.detail, "active": _burrow_offer.progress > 0.0, "pos": _burrow_offer.pos,
	}


func _hub_prompt() -> Dictionary:
	if _hub_offer.is_empty():
		return {}
	var station := sanctuary_hub.get_nearest_station(player.ground_pos)
	if station.is_empty():
		return {}
	return {
		"kind": "hub", "node_id": station.station, "title": station.name, "rarity": "", "action": "F — Open",
		"progress": 0.0, "color": Hud.AMBER, "detail": station.detail, "active": false, "pos": station.pos,
	}


## Reads once F has been held long enough, or when a shorter press ends. True when it did.
func _step_reading(dt: float, reads: bool, hold: bool) -> bool:
	if reads:
		var page := castle.get_nearest_lore(player.ground_pos)
		if page.id != _reading.get("id", ""):
			_read_time = 0.0
		_reading = page
		_read_time += dt
	if _reading.is_empty():
		return false
	var has_read := _read_time >= LORE_HOLD - 1e-4 if reads else not hold and not _is_overlay_up()
	if has_read:
		hud.push_page(_reading.title, _reading.body)
		audio.play_forage_event("lore", _reading.pos)
		_read_id = _reading.id
		_read_wait = LORE_GAP
	if has_read or not reads:
		_reading = {}
		_read_time = 0.0
	return has_read


## What does not fit is left lying where it grew.
func _take_plant(plant: Dictionary) -> void:
	audio.play_forage_event("pick", plant.pos)
	_stow(plant.item_id, plant.qty, plant.pos)


func _on_crystal_event(event: String, tier: String, pos: Vector3) -> void:
	if event != "full":
		audio.play_crystal_event(event, tier, pos)
		return
	audio.play_loot_event("full", tier, pos)
	_warn_full()


## Says how many went in. The rest stay on the ground.
func _pick_up(item_id: String, qty: int, _rarity: String, _pos: Vector3) -> int:
	var added: int = inventory.add_item(item_id, qty).added
	if added > 0:
		_announce(item_id, added)
	return added


## The contents of a chest. What does not fit is thrown out beside it.
func _take_loot(items: Array, _rarity: String, pos: Vector3) -> void:
	_haul_worth = 0
	for item: Dictionary in items:
		_haul_worth += Economy.sell_price(item.item_id, item.qty)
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


## The pack on the wizard's back is the satchel, as big and as full.
func _sync_backpack() -> void:
	player.set_satchel_visual(inventory.satchel_tier, maxf(float(inventory.used_slots()) / inventory.max_slots,
		inventory.total_weight() / inventory.max_weight))


## How much of its speed the load leaves the wizard. The Safe Pocket weighs nothing.
func get_encumbrance_speed_scale() -> float:
	var is_encumbered := inventory.total_weight() > inventory.max_weight * ENCUMBERED_AT + Inventory.SLACK
	return ENCUMBERED_PACE if is_encumbered else 1.0


## Marks the satchel's line for as long as it slows the wizard, and says so once.
func _show_encumbrance() -> void:
	var is_encumbered := get_encumbrance_speed_scale() < 1.0
	if is_encumbered:
		hud.satchel_pill.text += " · Heavy"
		hud.satchel_pill.add_theme_color_override("font_color", Hud.AMBER)
		if not _was_encumbered:
			hud.push_toast("Satchel Heavy", "Over %d%% weight: %d%% slower." % [roundi(ENCUMBERED_AT * 100.0),
				roundi((1.0 - ENCUMBERED_PACE) * 100.0)], Hud.AMBER)
	_was_encumbered = is_encumbered


## A thief's pick, which is never out of the Safe Pocket. {} when there is nothing to take, or
## when the wizard has made it out.
func _lose_to_thief(_thief: Node3D) -> Dictionary:
	return {} if hud.summary_panel.visible else inventory.take_stealable_from_main_satchel()


## The very thing that was stolen, back in the satchel. What does not fit waits in the nearest
## burrow.
func _take_back(item: Dictionary, pos: Vector3) -> void:
	var fit := inventory.add_item(item.id, item.qty)
	if fit.added > 0:
		hud.push_toast("Loot Recovered", "You take back your %s." % item.name, Hud.EMERALD)
	if fit.leftover > 0:
		var rest := item.duplicate()
		rest.qty = fit.leftover
		burrows.deposit_stolen_item("", rest, pos)
		_warn_full()


## Where something is from the wizard, as the live view shows it: the way the camera looks, or
## in the diorama the way the wizard does.
func _side_of(pos: Vector3) -> String:
	var ahead := -camera_rig.active_camera().global_basis.z if _is_perspective() else player.facing
	var way := pos - player.ground_pos
	var turn := Vector2(ahead.x, ahead.z).angle_to(Vector2(way.x, way.z))
	if absf(turn) <= PI * 0.25:
		return "Ahead of you"
	if absf(turn) >= PI * 0.75:
		return "Behind you"
	return "On your right" if turn > 0.0 else "On your left"


## _take_back() has told of what came back.
func _on_creature_alert(kind: String, msg: String, pos: Vector3) -> void:
	match kind:
		"thief_tug":
			# Whoever has made it out has nothing to fear.
			if not hud.summary_panel.visible:
				hud.push_toast("Goblin tugging your satchel!", "%s! Dash, blink or thrust." % _side_of(pos), Hud.CRIMSON)
				# At the pack, where the hand is, and so at the wizard's ear.
				audio.play_creature_event("thief_rustle", "goblin", player.backpack_world_position())
		"pickpocket":
			hud.push_toast("Pickpocketed!", msg, Hud.CRIMSON)
		"pickpocket_empty":
			hud.push_toast("Empty Pockets", msg, Hud.MUTED)
		"loot_lost":
			hud.push_toast("Loot Lost", msg, Hud.CRIMSON)
		"war_cry":
			hud.push_toast("Goblin Raiders", msg, Hud.CRIMSON)


func _on_guard_alert(kind: String, title: String, text: String, _pos: Vector3) -> void:
	var colors := {"greet": Hud.CYAN, "warn": Hud.AMBER, "hostile": Hud.CRIMSON, "defeated": Hud.GOLD}
	hud.push_toast(title, text, colors.get(kind, Hud.IVORY))
	if kind == "defeated":
		reputation.record_guard_assault(true)
		_sync_standing()


# The Oracles

## What no warden saw is not held against the wizard.
func _report_theft(find: Dictionary) -> void:
	guards.report_theft(find.pos, find.floor, find.title)
	if guards.was_last_theft_witnessed():
		reputation.record_witnessed_theft(_haul_worth)
		_sync_standing()


## Writes the wizard's standing down and lets the wardens know of it.
func _sync_standing() -> void:
	ledger.oracle_reputation = reputation.to_dict()
	ledger.save_profile()
	_brief_guards()


func _brief_guards() -> void:
	guards.set_reputation_state(reputation.is_hostile_on_sight(), reputation.has_peaceful_vault_access())


# The workshops

func _sync_learning() -> void:
	vitals.set_unlocked_spells(ledger.unlocked_spells)
	vitals.set_staff_focus_tier(ledger.staff_focus_tier)


func _sync_safe_pocket() -> void:
	ledger.set_safe_pocket(inventory.safe_pocket)
	ledger.save_profile()


func _on_safe_pocket_changed() -> void:
	_sync_safe_pocket()
	audio.play_hub_event("safe_lock", player.ground_pos)


## The workshop has struck the deal and written it down. The rest of the lab hears of it here.
func _on_transaction(kind: String, result: Dictionary) -> void:
	audio.play_hub_event(HUB_SOUNDS.get(kind, kind), player.ground_pos)
	_sync_learning()
	_sync_backpack()
	# Wardens already roused do not calm down by themselves.
	if result.get("cleared_wanted", false):
		guards.reset()
	_brief_guards()
	inventory_ui.refresh()


func _announce(item_id: String, qty: int) -> void:
	var item := Economy.get_item(item_id)
	var tier: Dictionary = Economy.RARITIES[item.rarity]
	hud.push_toast("%s x%d" % [item.name, qty], "%s, %d g" % [tier.label, Economy.sell_price(item_id, qty)], tier.color)


func _warn_full() -> void:
	if _full_wait <= 0.0:
		_full_wait = FULL_GAP
		hud.push_toast("Satchel Full", "Use, drop or bank something first.", Hud.AMBER)


func _extract() -> void:
	hud.show_extraction_summary(ledger.bank_expedition(inventory))
	audio.play_ui_event("extract_complete")
	inventory_ui.refresh()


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


## Down to nothing: the satchel is lost and the wizard wakes at the overlook. The stash, the
## Safe Pocket, and what is already siphoned or opened, stay as they are.
func _fall() -> void:
	inventory_ui.set_open(false)
	hub_ui.close()
	inventory.forfeit_main_satchel_on_defeat()
	_sync_safe_pocket()
	vitals.reset()
	creatures.reset()
	guards.reset()
	_brief_guards()
	_drop_magic()
	_busy = false
	_interact_spent = true
	warp_to(0)
	hud.push_toast("You Were Defeated", "The satchel is lost. Stash and Safe Pocket are safe.", Hud.AMBER)


## Ends every spell and thrust still under way.
func _drop_magic() -> void:
	spells.reset()
	melee.reset()
	_thrust_queued = false
	_thrust_way = Vector3.ZERO
	_glimpse = 0.0


func _on_satchel_opened() -> void:
	camera_rig.release_mouse(true)


## A button still down from the satchel is not a cast.
func _on_satchel_closed() -> void:
	camera_rig.release_mouse(false)
	_click_spent = Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT)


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
		return
	audio.play_forage_event("consume")


## A forbidden scroll is spent on one spell, free of mana, cast the way the wizard faces.
func _read_scroll(kind: String) -> void:
	inventory_ui.set_open(false)
	audio.play_spell_event("scroll", "scroll_" + kind, player.ground_pos)
	var cast := spells.cast_forbidden_scroll(kind, player.ground_pos, player.facing)
	for bolt: Dictionary in cast.get("bolts", []):
		_launch(bolt.origin, bolt.dir, bolt)
	if cast.has("recall_pos"):
		_put_down(cast.recall_pos, Layout.REGIONS[0].warp_yaw)


func _on_item_dropped(item_id: String, qty: int, rarity: String, value: int) -> void:
	crystals.spawn_drop(item_id, qty, rarity, player.ground_pos, value)


# Sound

func _step_sound(dt: float) -> void:
	_sync_ascii_audio()
	audio.set_indoor_floor(cur_floor, castle.get_dais_pos())
	var at := player.visual_position()
	_stride += player.velocity.length() * dt
	if _stride >= (SPRINT_STRIDE if player.sprinting else WALK_STRIDE):
		_stride = 0.0
		var is_paved := _is_on_castle(at.x, at.z, player.ground_pos.y)
		audio.play_footstep("stone" if is_paved else _surface_at(at.x, at.z), at, player.sprinting)
	var fire := _fires[0]
	for flame in _fires:
		if flame.distance_squared_to(at) < fire.distance_squared_to(at):
			fire = flame
	audio.step(dt, at + Vector3.UP * EAR_HEIGHT, regions.get_region_status().current_id,
		float(camera_rig.mode == CameraRig.Mode.FIRST_PERSON), fire)


## The sounds follow the ASCII in the picture, unless the audio lab says otherwise.
func _sync_ascii_audio() -> void:
	if _ascii_heard == ascii.mode:
		return
	_ascii_heard = ascii.mode
	audio.set_visual_ascii_mode(ascii.mode)
	inventory_ui.sync_audio_lab()


func _cycle_music() -> void:
	var track := audio.cycle_music_style()
	inventory_ui.sync_audio_lab()
	hud.push_toast("Music: %s" % track.name)


## Lets whoever is speaking finish. Returns whether the line was said.
func _say(voice_id: String) -> bool:
	return not audio.voice_player.playing and not audio.play_voice(voice_id).is_empty()


## What the wizard walks on, as CozyAudio.play_footstep() names it.
static func _surface_at(x: float, z: float) -> String:
	for deck in Layout.DECKS:
		var on := Layout.on_deck(deck, x, z)
		if on.x >= 0.0 and on.x <= 1.0 and absf(on.y) <= deck.half:
			return "wood" if deck.kind == "boardwalk" else "stone"
	if Layout.is_in_water(x, z):
		return "water"
	if Layout.road_weight(x, z) > 0.5:
		return "stone" if Layout.get_region_at(x, z).get("id", "") == "citadel" else "dirt"
	return "grass"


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
			_sync_ascii_audio()
		KEY_N:
			_cycle_music()
		KEY_X:
			if camera_rig.mode == CameraRig.Mode.THIRD_PERSON_OTS:
				camera_rig.toggle_shoulder()
		KEY_M:
			if not _is_perspective():
				_cast_queued = false
				player.toggle_control_mode()
		KEY_Q, KEY_E:
			# Turns the diorama. In the other views the held key looks round instead.
			camera_rig.rotate_iso_step(-1 if event.physical_keycode == KEY_Q else 1)
		KEY_1, KEY_2, KEY_3:
			if not _is_perspective():
				camera_rig.set_iso_zoom(event.physical_keycode - KEY_1)
		KEY_4:
			_cycle_spell(1)
		KEY_5, KEY_CTRL:
			if not _is_overlay_up():
				_raise_shield()
		KEY_K:
			_thrust_queued = true
		KEY_U:
			_set_art_version(not art_v2)
			hud.push_toast("Art: Version %s" % ("B" if art_v2 else "A"), "Refined models" if art_v2 else "First models")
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
			toggle_reveal()
		KEY_F1, KEY_F2, KEY_F3, KEY_F4, KEY_F5, KEY_F6, KEY_F7, KEY_F8:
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
		_cycle_spell(-1 if event.button_index == MOUSE_BUTTON_WHEEL_UP else 1)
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


## Closes the satchel, a workshop or the summary, leaves first person, or lets go of the mouse,
## or else ends the game.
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


## The satchel, a workshop or the summary covers the world, and the wizard waits.
func _is_overlay_up() -> bool:
	return _is_card_open() or hud.summary_panel.visible


func _is_card_open() -> bool:
	return inventory_ui.is_open() or hub_ui.is_open()


func _is_perspective() -> bool:
	return camera_rig.mode != CameraRig.Mode.DIORAMA_25D


## Whether a view that steers by the mouse has let go of it.
func _is_mouse_away() -> bool:
	return _is_perspective() and camera_rig.mouse_released


func _is_click_to_move() -> bool:
	return player.control_mode == Player.CLICK_TO_MOVE and not _is_perspective()


# Getting about

## Takes the wizard to one of CozyLayout.REGIONS.
func warp_to(index: int) -> void:
	var region := Layout.REGIONS[index]
	_put_down(region.warp_pos, region.warp_yaw)


func _put_down(pos: Vector3, yaw: float) -> void:
	_cast_queued = false
	_hub_offer = {}
	_burrow_offer = {}
	player.teleport_to(pos, yaw)
	camera_rig.jump_to(player.visual_position(), yaw)
	_arrive()


## The next run: other finds in other places. The stash, the gold, the Safe Pocket and all that
## was learnt or done are kept.
func new_expedition() -> void:
	expedition_seed += 1
	reset_lab()


## Back to the overlook, the opening view and the fantasy, with this expedition begun anew.
## The art style, the ASCII, the control scheme, the pose rate and the spell stay as set.
func reset_lab() -> void:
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
	burrows.reset()
	crystals.spawn_expedition(expedition_seed)
	loot.spawn_expedition(expedition_seed)
	foraging.reset(expedition_seed)
	_busy = false
	_interact_spent = true
	_reading = {}
	_read_time = 0.0
	_read_id = ""
	_stride = 0.0
	reveal_target = 0.0
	_reveal_time = 0.0
	reveal = 0.0
	_apply_reveal()
	creatures.reset()
	guards.reset()
	_brief_guards()
	_sync_backpack()
	camera_rig.release_mouse(false)
	camera_rig.set_aim_hold(false)
	camera_rig.set_mode(CameraRig.Mode.DIORAMA_25D, true)
	if camera_rig.shoulder < 0.0:
		camera_rig.toggle_shoulder()
	camera_rig.set_iso_zoom(CameraRig.DEFAULT_ZOOM)
	# Back to north the short way round.
	var quarters := camera_rig.yaw_index
	for i in (1 if quarters == 3 else quarters):
		camera_rig.rotate_iso_step(1 if quarters == 3 else -1)
	warp_to(0)


## Wakes the land around the wizard at once, so nothing is missing on the first frame.
func _arrive() -> void:
	_stream(0.0)
	regions.step(0.0)
	style.attach_camera(camera_rig.active_camera())
	cur_floor = castle.current_floor_for(player.ground_pos)
	castle.update_cutaway(player.ground_pos, _is_perspective())
	_refresh_hud(0.0)


## Keeps the pocket the wizard is in and its neighbours awake, with all that lives there.
func _stream(dt: float) -> void:
	regions.update_streaming(player.visual_position(), dt)
	var awake: Array[String] = regions.get_region_status().active_ids
	creatures.set_active_regions(awake)
	crystals.set_active_regions(awake)
	loot.set_active_regions(awake)
	foraging.update_streaming(awake)
	ascii.set_active_regions(awake)


func _refresh_hud(dt: float) -> void:
	var status := regions.get_region_status()
	hud.set_perspective(camera_rig.mode)
	hud.set_style(style.style)
	hud.set_ascii(ascii.mode)
	hud.set_aiming(camera_rig.aim_hold and camera_rig.mode == CameraRig.Mode.THIRD_PERSON_OTS)
	# The back of the castle is nearer the moor than the terrace it stands on.
	var place: String = Layout.get_region("citadel").name if cur_floor > 0 else status.current_name
	hud.set_region(place, "%d / %d Regions Loaded" % [status.active, status.total], castle.get_floor_label(cur_floor))
	hud.update_vitals(vitals.get_stats())
	hud.update_satchel_badge(inventory.used_slots(), inventory.max_slots, inventory.total_weight(), inventory.max_weight,
		inventory.total_value())
	_show_encumbrance()
	hud.update_standing(reputation.get_rank(), inventory.safe_pocket.size(), inventory.safe_pocket_capacity())
	hud.step(dt)


# The reveal

func toggle_reveal() -> void:
	reveal_target = 1.0 - reveal_target
	if reveal_target == 1.0 and _whisper_wait <= 0.0 and _say(WHISPERS[_whispers % WHISPERS.size()]):
		_whispers += 1
		_whisper_wait = WHISPER_GAP


func _apply_reveal() -> void:
	regions.set_reveal(reveal)
	horizon.set_reveal(reveal)
	player.set_reveal(reveal)
	camera_rig.set_reveal(reveal)
	creatures.set_reveal(reveal)
	castle.set_reveal(reveal)
	guards.set_reveal(reveal)
	foraging.set_reveal(reveal)
	ascii.set_reveal(reveal)
	vitals.set_reveal(reveal)
	crystals.set_reveal(reveal)
	loot.set_reveal(reveal)
	sanctuary_hub.set_reveal(reveal)
	burrows.set_reveal(reveal)
	spells.set_reveal(reveal)
	for bolt in bolts:
		bolt.set_reveal(reveal)
	style.set_reveal(reveal)
	hud.set_reveal(reveal)
	inventory_ui.set_reveal(reveal)
	hub_ui.set_reveal(reveal)
	sky_paint.set_shader_parameter("reveal", reveal)


# The view

## Switches to one of CozyStyle.Style.
func set_style(index: int) -> void:
	style.style = index as Style.Style
	regions.set_style_mode(Style.STYLE_KEYS[index])
	_fit_window()


## All the lab in Version B, the refined models, or in Version A, the first ones.
func _set_art_version(use_v2: bool) -> void:
	art_v2 = use_v2
	var parts: Array[Node] = [player, castle, guards, creatures, burrows, sanctuary_hub, foraging, crystals, loot, regions,
		inventory_ui, hub_ui]
	for part in parts:
		part.set_art_version(use_v2)


func _fit_window() -> void:
	fit_view(Vector2i(get_viewport().get_visible_rect().size))


## Applies the art style to a window of this size.
func fit_view(window: Vector2i) -> void:
	style.apply(style.style, window, world_viewport, world_view, camera_rig.active_camera(), environment, moon, reveal)
	environment.fog_density = FOG_DENSITY[style.style]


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
