extends Node
## The cozy lab, playable: four pockets of one island and the valley beyond, seen as a
## diorama, over the wizard's shoulder or through their eyes, in three art styles. The world
## is drawn in its own viewport, so it can run at a lower resolution while the overlay stays
## sharp.
##
## An expedition runs through it: siphon crystals, open chests, keep clear of the skeletons
## and carry the satchel out through the waystone. The modules do the work and know nothing
## of each other; this script reads the keys and passes the news between them.
##
## Everything advances in step(), so a test can play the real thing tick by tick.

const Layout := preload("res://cozy_lab/scripts/cozy_layout.gd")
const Regions := preload("res://cozy_lab/scripts/cozy_regions.gd")
const Horizon := preload("res://cozy_lab/scripts/cozy_horizon.gd")
const CameraRig := preload("res://cozy_lab/scripts/cozy_camera_rig.gd")
const Player := preload("res://cozy_lab/scripts/cozy_player.gd")
const Creatures := preload("res://cozy_lab/scripts/cozy_creatures.gd")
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
const EAR_HEIGHT := 1.4
const FLAME_HEIGHT := 1.2
const AUDIO_FADE_MSEC := 80
## What still answers while the satchel is open.
const SATCHEL_KEYS: Array[Key] = [KEY_TAB, KEY_ESCAPE, KEY_B, KEY_QUOTELEFT, KEY_V, KEY_G, KEY_N, KEY_F11]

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
var expedition_seed := 1
var bolts_root: Node3D
var bolts: Array[Bolt] = []         ## in flight or bursting
var reveal := 0.0                   ## 0 fantasy, 1 circuit
var reveal_target := 0.0
var sky_clock := 0.0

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
var _fires: Array[Vector3] = []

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

	var start := Layout.REGIONS[0]
	camera_rig = CameraRig.new()
	world_viewport.add_child(camera_rig)
	camera_rig.setup(Layout.get_ground_height, regions.is_solid_bolt_obstacle)
	camera_rig.persp_camera.far = PERSPECTIVE_FAR
	camera_rig.iso_camera.far = DIORAMA_FAR
	player = Player.new()
	world_viewport.add_child(player)
	player.camera_rig = camera_rig
	player.setup(start.warp_pos, start.warp_yaw, Layout.get_ground_height, Layout.is_walkable, regions.is_blocked)
	camera_rig.jump_to(player.visual_position(), start.warp_yaw)

	bolts_root = Node3D.new()
	bolts_root.name = "Bolts"
	world_viewport.add_child(bolts_root)
	creatures = Creatures.new()
	world_viewport.add_child(creatures)
	creatures.setup(Layout.get_ground_height, Layout.is_walkable, regions.is_blocked)
	camera_rig.target_3d_fn = creatures.is_creature_at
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
	get_viewport().size_changed.connect(_fit_window)
	set_style(Style.Style.HYBRID)
	_apply_reveal()
	_sync_ascii_audio()
	_arrive()


func _prepare_expedition() -> void:
	vitals = Vitals.new()
	world_viewport.add_child(vitals)
	crystals = Crystals.new()
	world_viewport.add_child(crystals)
	crystals.setup(Layout.get_ground_height, Layout.is_walkable, regions.is_blocked)
	loot = Loot.new()
	world_viewport.add_child(loot)
	loot.setup(Layout.get_ground_height, Economy)
	regions.hide_interactive_statics()
	crystals.spawn_expedition(expedition_seed)
	loot.spawn_expedition(expedition_seed)
	ledger = Economy.ExpeditionLedger.new(persist_profile)
	inventory = Inventory.new(ledger.satchel_tier)

	audio = Audio.new()
	world_viewport.add_child(audio)
	audio.setup(Vector3(4.5, -0.5, 2.5))
	creatures.on_sound_fn = audio.play_creature_event
	creatures.on_player_hit_fn = _on_player_hit
	for places: Array in Regions.DRESSING.values():
		for place: Array in places:
			if place[0] == "camp_brazier":
				_fires.append(Vector3(place[1], Layout.get_ground_height(place[1], place[2]) + FLAME_HEIGHT, place[2]))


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
## whatever the prompt offers. The wizard does none of this while the satchel or the summary
## is up. Returns what CozyPlayer.step_player() does.
func step(dt: float, move_input := Vector2.ZERO, sprint := false, cursor_override: Variant = null,
		cast_pressed := false, aim_hold := false, interact_hold := false) -> Dictionary:
	_hurt = false
	_no_mana_wait = maxf(0.0, _no_mana_wait - dt)
	_full_wait = maxf(0.0, _full_wait - dt)
	_chant_wait = maxf(0.0, _chant_wait - dt)
	_whisper_wait = maxf(0.0, _whisper_wait - dt)
	_step_bolts(dt)

	if _is_overlay_up():
		move_input = Vector2.ZERO
		sprint = false
		cast_pressed = false
		aim_hold = false
		interact_hold = false
		_cast_queued = false
		player.clear_move_target()
	var aim: Vector3 = pointer_to_world() if cursor_override == null or _is_perspective() else cursor_override
	var way := camera_rig.world_move_from_input(move_input)
	if _busy:
		way *= BUSY_PACE
		player.clear_move_target()
	var breath := vitals.step(dt, player.ground_pos, way != Vector2.ZERO or player.has_move_target, sprint, _busy)
	var spell := _pay_for_spell(dt) if cast_pressed or _cast_queued else {}
	var shot := player.step_player(dt, way, breath.sprinting_allowed, aim, not spell.is_empty(), camera_rig.mode, aim_hold)
	if shot.fired:
		_cast_queued = false
		_cast(shot.origin, shot.dir, spell)
	camera_rig.set_aim_hold(aim_hold)
	camera_rig.step(dt, player.visual_position(), player.sprinting, player.velocity.length(), shot.fired)
	# A switch to or from the diorama changes cameras partway through.
	style.attach_camera(camera_rig.active_camera())

	_stream(dt)
	creatures.step(dt, player.ground_pos)
	_interact(dt, interact_hold)
	if _reveal_time != reveal_target:
		_reveal_time = move_toward(_reveal_time, reveal_target, dt / REVEAL_TIME)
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

## The spell cast this tick, now paid for, or {} if it cannot be. One that only has to wait
## for the cooldown stays queued.
func _pay_for_spell(dt: float) -> Dictionary:
	# step_player() counts this tick off its own cooldown before it fires.
	if player.cast_cooldown > dt:
		return {}
	var cast := vitals.try_cast_spell()
	if cast.ok:
		return cast.spell
	if cast.reason != "cooldown":
		_cast_queued = false
	if cast.reason == "insufficient_mana":
		_lack_mana(cast.spell.id)
	return {}


func _lack_mana(spell_id: String) -> void:
	if _no_mana_wait > 0.0:
		return
	_no_mana_wait = NO_MANA_GAP
	audio.play_spell_event("no_mana", spell_id, player.crystal_world_position())


func _cast(origin: Vector3, dir: Vector3, spell: Dictionary) -> void:
	var bolt := Bolt.new()
	bolts_root.add_child(bolt)
	bolt.setup(origin, dir, _stops_bolt.bind(spell.damage), reveal)
	bolts.append(bolt)
	_bolt_spells[bolt] = spell
	var ahead := BURST_AHEAD if camera_rig.mode == CameraRig.Mode.FIRST_PERSON else 0.0
	ascii.spawn_spell_burst(origin + dir * ahead, BURST_GLYPHS)
	audio.play_spell_event("cast", spell.id, origin)
	if spell.id == "aether_surge" and _chant_wait <= 0.0 and _say("voice_wizard_chant"):
		_chant_wait = CHANT_GAP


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


## Walls stop bolts, and so do the creatures they hit.
func _stops_bolt(pos: Vector3, damage := 1) -> bool:
	return regions.is_solid_bolt_obstacle(pos) or creatures.check_bolt_hit(pos, damage)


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
		_lack_mana("arcane_aegis")


# The expedition

## Only what the prompt shows gets the held F, so a crystal and a chest never both answer.
func _interact(dt: float, hold: bool) -> void:
	if not hold:
		_interact_spent = false
	elif _hurt:
		_interact_spent = true
	var kind: String = _find_prompt().get("kind", "") if hold and not _interact_spent else ""
	var at := player.ground_pos
	var siphon := crystals.step(dt, at, player.crystal_world_position(), kind == "crystal", _hurt, vitals,
		_on_crystal_event, _pick_up)
	var find := loot.step(dt, at, kind == "chest" or kind == "waystone", _hurt, creatures.guards,
		audio.play_loot_event, _take_loot)
	if siphon.shattered or find.opened != "" or find.extraction_completed:
		_interact_spent = true
	_busy = siphon.is_siphoning or find.is_channeling
	audio.update_crystal_audio(dt, siphon.nearest_dist, siphon.nearest_tier, siphon.is_siphoning, siphon.progress,
		siphon.nearest_pos)
	audio.update_extraction_audio(dt, find.is_channeling, find.extraction_progress, find.threat_nearby, loot.waystone_pos)
	audio.set_tension_active((find.is_channeling or find.threat_nearby) and not hud.summary_panel.visible)
	if find.extraction_completed:
		_extract()
	hud.set_prompt({} if _is_overlay_up() else _find_prompt(), find.threat_nearby)


## What F would do here: go on with what it is doing, or else begin with the nearest thing.
func _find_prompt() -> Dictionary:
	var crystal := crystals.get_nearest_prompt(player.ground_pos)
	var other := loot.get_nearest_prompt(player.ground_pos)
	if crystal.is_empty() or other.is_empty():
		return other if crystal.is_empty() else crystal
	if crystal.active or other.active:
		return crystal if crystal.active else other
	return crystal if crystal.distance <= other.distance else other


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
	for item: Dictionary in items:
		var fit := inventory.add_item(item.item_id, item.qty)
		if fit.added > 0:
			_announce(item.item_id, fit.added)
		if fit.leftover > 0:
			crystals.spawn_drop(item.item_id, fit.leftover, item.rarity, pos, item.value)
			audio.play_loot_event("full", item.rarity, pos)
			_warn_full()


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


## Down to nothing: the satchel is lost and the wizard wakes at the overlook. The stash, and
## what is already siphoned or opened, stay as they are.
func _fall() -> void:
	inventory_ui.set_open(false)
	inventory.clear()
	vitals.reset()
	creatures.reset()
	_busy = false
	_interact_spent = true
	warp_to(0)
	hud.push_toast("You Were Defeated", "The satchel is lost. The stash is safe.", Hud.AMBER)


func _on_satchel_opened() -> void:
	camera_rig.release_mouse(true)


## A button still down from the satchel is not a cast.
func _on_satchel_closed() -> void:
	camera_rig.release_mouse(false)
	_click_spent = Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT)


func _on_item_used(_slot_idx: int, effect: Dictionary) -> void:
	vitals.restore_mana(effect.get("mana", 0.0))
	vitals.heal(effect.get("health", 0.0))
	vitals.stamina = minf(vitals.max_stamina, vitals.stamina + effect.get("stamina", 0.0))


func _on_item_dropped(item_id: String, qty: int, rarity: String, value: int) -> void:
	crystals.spawn_drop(item_id, qty, rarity, player.ground_pos, value)


# Sound

func _step_sound(dt: float) -> void:
	_sync_ascii_audio()
	var at := player.visual_position()
	_stride += player.velocity.length() * dt
	if _stride >= (SPRINT_STRIDE if player.sprinting else WALK_STRIDE):
		_stride = 0.0
		audio.play_footstep(_surface_at(at.x, at.z), at, player.sprinting)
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
		if not inventory_ui.is_open() and camera_rig.wants_mouse_capture():
			camera_rig.add_look_delta(event.screen_relative)
		return
	if not (event is InputEventKey or event is InputEventMouseButton) or not event.pressed or event.is_echo():
		return
	if event is InputEventMouseButton:
		if not _is_overlay_up():
			_click(event)
		return
	if inventory_ui.is_open() and event.physical_keycode not in SATCHEL_KEYS:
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
		KEY_T:
			player.cycle_pose_rate()
		KEY_H:
			hud.toggle_panel()
		KEY_TAB:
			inventory_ui.toggle()
		KEY_B, KEY_QUOTELEFT:
			toggle_reveal()
		KEY_F1, KEY_F2, KEY_F3, KEY_F4:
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
	elif event.button_index == MOUSE_BUTTON_LEFT and walks:
		player.set_move_target(_aim_at(event.position))
	elif event.button_index == (MOUSE_BUTTON_RIGHT if walks else MOUSE_BUTTON_LEFT):
		_cast_queued = true
	else:
		return
	get_viewport().set_input_as_handled()


## Closes the satchel or the summary, leaves first person, or lets go of the mouse, or else
## ends the game.
func _back_out() -> void:
	if inventory_ui.is_open():
		inventory_ui.set_open(false)
	elif hud.summary_panel.visible:
		hud.hide_extraction_summary()
	elif camera_rig.mode == CameraRig.Mode.FIRST_PERSON:
		camera_rig.release_mouse(false)
		camera_rig.toggle_first_person()
	elif camera_rig.wants_mouse_capture():
		camera_rig.release_mouse(true)
	else:
		get_tree().quit()


## The satchel or the summary covers the world, and the wizard waits.
func _is_overlay_up() -> bool:
	return inventory_ui.is_open() or hud.summary_panel.visible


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
	_cast_queued = false
	player.teleport_to(region.warp_pos, region.warp_yaw)
	camera_rig.jump_to(player.visual_position(), region.warp_yaw)
	_arrive()


## The next run: other finds in other places. The stash and the gold are kept.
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
	hud.hide_extraction_summary()
	inventory.clear()
	vitals.reset()
	crystals.spawn_expedition(expedition_seed)
	loot.spawn_expedition(expedition_seed)
	_busy = false
	_interact_spent = true
	_stride = 0.0
	reveal_target = 0.0
	_reveal_time = 0.0
	reveal = 0.0
	_apply_reveal()
	creatures.reset()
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
	_refresh_hud(0.0)


## Keeps the pocket the wizard is in and its neighbours awake, with all that lives there.
func _stream(dt: float) -> void:
	regions.update_streaming(player.visual_position(), dt)
	var awake: Array[String] = regions.get_region_status().active_ids
	creatures.set_active_regions(awake)
	crystals.set_active_regions(awake)
	loot.set_active_regions(awake)
	ascii.set_active_regions(awake)


func _refresh_hud(dt: float) -> void:
	var status := regions.get_region_status()
	hud.set_perspective(camera_rig.mode)
	hud.set_style(style.style)
	hud.set_ascii(ascii.mode)
	hud.set_aiming(camera_rig.aim_hold and camera_rig.mode == CameraRig.Mode.THIRD_PERSON_OTS)
	hud.set_region(status.current_name, "%d / %d Regions Loaded" % [status.active, status.total])
	hud.update_vitals(vitals.get_stats())
	hud.update_satchel_badge(inventory.used_slots(), inventory.max_slots, inventory.total_weight(), inventory.max_weight,
		inventory.total_value())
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
	ascii.set_reveal(reveal)
	vitals.set_reveal(reveal)
	crystals.set_reveal(reveal)
	loot.set_reveal(reveal)
	for bolt in bolts:
		bolt.set_reveal(reveal)
	style.set_reveal(reveal)
	hud.set_reveal(reveal)
	inventory_ui.set_reveal(reveal)
	sky_paint.set_shader_parameter("reveal", reveal)


# The view

## Switches to one of CozyStyle.Style.
func set_style(index: int) -> void:
	style.style = index as Style.Style
	regions.set_style_mode(Style.STYLE_KEYS[index])
	_fit_window()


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
