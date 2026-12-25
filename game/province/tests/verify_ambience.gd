extends SceneTree
## Check West Bank placement, motion, frame cost and the three procedural loops.
##   godot --headless --path game --script res://province/tests/verify_ambience.gd

const Ambience := preload("res://province/scripts/province_ambience.gd")
const Data := preload("res://province/scripts/province_data.gd")
const Relief := preload("res://province/scripts/province_relief.gd")
const Terrain := preload("res://province/scripts/province_terrain.gd")
const World := preload("res://province/scripts/province_world.gd")

const TICK := 1.0 / 60.0
const COUNTS := {"fireflies": 220, "moths": 75, "petals": 90, "mist": 55}
const FAR_AWAY := Vector3(290, 0, -290)
const STEP_LIMIT_US := 500.0

var watch := Watch.new()
var failed := 0
var terrain: Terrain
var world: World
var life: Ambience
var lamps: Array[Vector3] = []


## Collects every error and warning the engine reports.
class Watch extends Logger:
	var lines: Array[String] = []
	var _lock := Mutex.new()

	func _log_error(_function: String, file: String, line: int, code: String, rationale: String,
			_editor_notify: bool, _error_type: int, _backtraces: Array[ScriptBacktrace]) -> void:
		_lock.lock()
		lines.append("%s:%d %s" % [file, line, rationale if rationale != "" else code])
		_lock.unlock()


func _initialize() -> void:
	OS.add_logger(watch)
	create_timer(120.0).timeout.connect(func() -> void:
		print("FAIL  timed out")
		quit(1))
	_run.call_deferred()


func _run() -> void:
	var script: Script = Ambience
	if not script.can_instantiate():
		print("FAIL  ambience script failed to compile")
		OS.remove_logger(watch)
		quit(1)
		return
	terrain = Terrain.new()
	world = World.new()
	root.add_child(terrain)
	root.add_child(world)
	terrain.build()
	world.build(terrain)
	for lamp in world.lamps:
		lamps.append(lamp.pos)
	life = Ambience.new()
	root.add_child(life)
	life.setup(terrain, lamps)
	await process_frame

	_layers()
	_fireflies()
	_moths()
	_petals()
	_mist()
	_streaming()
	_sound()
	_reveal()
	_cost()
	_same_again()

	title("stats")
	var stats := life.get_stats()
	for key: String in stats:
		note("%s: %s" % [key, stats[key]])

	life.free()
	world.free()
	terrain.free()
	await process_frame
	title("engine")
	check(watch.lines.is_empty(), "0 engine errors or warnings (%d seen)" % watch.lines.size())
	for line in watch.lines.slice(0, 12):
		note(line)

	print("\nALL OK" if failed == 0 else "\n%d FAILED" % failed)
	OS.remove_logger(watch)
	quit(1 if failed > 0 else 0)


func check(ok: bool, what: String) -> void:
	print(("ok    " if ok else "FAIL  ") + what)
	if not ok:
		failed += 1


func note(what: String) -> void:
	print("      " + what)


func title(what: String) -> void:
	print("\n== " + what)


## Where to stand to see each kind.
func stops(kind: String) -> Array[Vector3]:
	var spots: Array[Vector3] = []
	if kind == "fireflies":
		for haunt: Array in Ambience.FIREFLY_HAUNTS:
			spots.append(on_ground(haunt[0]))
	else:
		for id: String in ["gnarled_jungle", "fallen_monolith", "thornhold_camp", "crystal_quarry", "blightmire", "stilt_coven", "sunken_mine", "west_tithe", "leyline_forge"]:
			spots.append(on_ground(Data.get_poi(id).center))
		spots.append(on_ground(Vector2(-58, 4)))
	return spots


func on_ground(at: Vector2) -> Vector3:
	return Vector3(at.x, Terrain.sample_height(at.x, at.y), at.y)


func _layers() -> void:
	title("layers")
	var stats := life.get_stats()
	note("built in %.1f ms, %.1f ms of it sound" % [stats.build_ms, stats.audio_ms])
	check(stats.audio_ms < 40.0, "all three loops bake in under 40 ms")
	check(life.name == "ProvinceAmbience" and life.transform == Transform3D.IDENTITY, "ProvinceAmbience sits at the origin")
	for kind: String in COUNTS:
		check(stats[kind] == COUNTS[kind], "%d %s" % [stats[kind], kind])
	var batches := life.find_children("*", "MultiMeshInstance3D", true, false)
	check(batches.size() == 4, "4 MultiMeshes")
	check(life.find_children("*", "Light3D", true, false).is_empty(), "no extra lights")
	check(batches.all(func(node: MultiMeshInstance3D) -> bool:
		return node.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_OFF), "none cast shadows")
	check(batches.all(func(node: MultiMeshInstance3D) -> bool:
		var paint := node.material_override as StandardMaterial3D
		return paint.shading_mode == BaseMaterial3D.SHADING_MODE_UNSHADED and paint.vertex_color_use_as_albedo), "all unshaded, coloured one by one")
	var mist: StandardMaterial3D = life._swarms["mist"].node.material_override
	check(mist.transparency == BaseMaterial3D.TRANSPARENCY_ALPHA and mist.depth_draw_mode == BaseMaterial3D.DEPTH_DRAW_DISABLED,
			"mist blends without writing depth")
	life.setup(terrain, lamps)
	check(life.get_child_count() == 8, "a second setup() adds nothing")


func _fireflies() -> void:
	title("fireflies")
	var swarm: Ambience.Swarm = life._swarms["fireflies"]
	var in_west := 0
	for home in swarm.homes:
		in_west += int(home.x < -10.0 and Vector2(home.x, home.z).length() > 40.0)
	check(in_west == 180, "%d on the West Bank, %d at the starts" % [in_west, swarm.homes.size() - in_west])

	var low := INF
	var high := -INF
	var fastest := 0.0
	var pace_low := INF
	var pace_high := 0.0
	var glowing := 0.0
	var looks := 0
	var mismatches := 0
	for stop in stops("fireflies"):
		life.step(0.0, stop)
		var spots := {}
		var walked := {}
		for turn in 600:
			life.step(TICK, stop)
			glowing += float(life.shown("fireflies").size()) / swarm.awake.size() if turn % 60 == 0 else 0.0
			looks += int(turn % 60 == 0)
			for fly: Ambience.Firefly in swarm.awake:
				if fly.home.distance_to(stop) > 60.0:
					continue
				var at := fly.spot(life._clock)
				if swarm.buffer[fly.slot] > 0.0 and not spot_of(swarm, fly).is_equal_approx(at):
					mismatches += 1
				if spots.has(fly):
					var gone: float = at.distance_to(spots[fly])
					fastest = maxf(fastest, gone / TICK)
					walked[fly] = walked.get(fly, 0.0) + gone
				spots[fly] = at
				if turn % 6 == 0:
					var above := at.y - Terrain.sample_height(at.x, at.z)
					low = minf(low, above)
					high = maxf(high, above)
		for fly: Ambience.Firefly in walked:
			var pace: float = walked[fly] / (599.0 * TICK)
			pace_low = minf(pace_low, pace)
			pace_high = maxf(pace_high, pace)
	check(mismatches == 0, "visible transforms follow the sampled paths")
	check(low >= 0.4 and high <= 1.8, "stay %.2f to %.2f m above the ground" % [low, high])
	check(pace_low > 0.25 and pace_high < 0.85, "drift at %.2f to %.2f m/s over ten seconds" % [pace_low, pace_high])
	check(fastest < 1.3, "never dart (%.2f m/s at most)" % fastest)
	glowing /= looks
	check(glowing >= 0.55 and glowing <= 0.65, "%.0f%% glow at a time" % (glowing * 100.0))

	var biggest := 0.0
	var jump := 0.0
	for fly: Ambience.Firefly in swarm.members:
		biggest = maxf(biggest, fly.size)
		var last := fly.glow(0.0)
		for turn in 330:
			var now := fly.glow((turn + 1) * TICK)
			jump = maxf(jump, absf(now - last))
			last = now
	check(biggest <= 0.035, "peak radius at most %.3f m" % biggest)
	check(jump < 0.08, "brighten and fade smoothly (%.3f a tick at most)" % jump)


func _moths() -> void:
	title("moths")
	var swarm: Ambience.Swarm = life._swarms["moths"]
	var astray := 0
	var homeless := 0
	var beats := [INF, 0.0]
	for moth: Ambience.Moth in swarm.members:
		homeless += int(not lamps.any(func(lamp: Vector3) -> bool: return Vector2(lamp.x - moth.home.x, lamp.z - moth.home.z).length() < 0.01))
		beats = [minf(beats[0], moth.flap / TAU), maxf(beats[1], moth.flap / TAU)]
	check(homeless == 0, "every moth has a lamp of the world's (%d lamps)" % life._lamps.size())
	check(beats[0] >= 12.0 and beats[1] <= 16.0, "wings beat %.1f to %.1f times a second" % beats)
	var low := INF
	for stop in stops("moths"):
		for turn in 120:
			life.step(TICK * 3.0, stop)
			for moth: Ambience.Moth in swarm.awake:
				var at := spot_of(swarm, moth)
				var away := Vector2(at.x - moth.home.x, at.z - moth.home.z).length()
				astray += int(away < 0.39 or away > 1.41)
				low = minf(low, at.y - Terrain.sample_height(at.x, at.z))
	check(astray == 0, "circle 0.4 to 1.4 m out")
	check(low > 0.2, "clear the ground (%.2f m at least)" % low)


func _petals() -> void:
	title("petals")
	var swarm: Ambience.Swarm = life._swarms["petals"]
	var outside := 0
	var low := INF
	var high := -INF
	var slow := INF
	var fast := 0.0
	for petal: Ambience.Petal in swarm.members:
		var pace := petal.pace * (Ambience.PETAL_TOP - Ambience.PETAL_LOW)
		slow = minf(slow, pace)
		fast = maxf(fast, pace)
	for stop in stops("petals").slice(0, 3):
		for turn in 400:
			life.step(TICK * 3.0, stop)
			for petal: Ambience.Petal in swarm.awake:
				var at := spot_of(swarm, petal)
				var above := at.y - Terrain.sample_height(at.x, at.z)
				low = minf(low, above)
				high = maxf(high, above)
				outside += int(not Ambience.CANOPIES.any(func(canopy: Array) -> bool:
					return Vector2(at.x, at.z).distance_to(canopy[0]) < canopy[2] + 0.5))
	check(outside == 0, "stay under the three canopies")
	check(low >= 0.149 and high <= 5.501, "fall from %.2f m to %.2f m" % [high, low])
	check(slow >= 0.34 and fast <= 0.66, "at %.2f to %.2f m/s" % [slow, fast])
	var center := on_ground(Data.get_poi("gnarled_jungle").center)
	life.step(TICK, center)
	var before := life.shown("petals")
	life.step(TICK, center)
	life.step(TICK, center)
	var after := life.shown("petals")
	var falling := 0
	for k in mini(before.size(), after.size()):
		var drop := before[k].y - after[k].y
		falling += int((drop > 0.005 and drop < 0.034) or drop < -5.3)
	check(falling == before.size() and falling > 0, "every petal advances or recycles within two 60 Hz frames")


func _mist() -> void:
	title("mist")
	var swarm: Ambience.Swarm = life._swarms["mist"]
	var low := INF
	var high := -INF
	var thickest := 0.0
	var on_road := 0
	var dry := 0
	for stop in stops("mist"):
		for turn in 100:
			life.step(0.25, stop)
			for wisp: Ambience.Wisp in swarm.awake:
				var at := spot_of(swarm, wisp)
				var above := at.y - life._surface(at.x, at.z)
				low = minf(low, above)
				high = maxf(high, above)
				thickest = maxf(thickest, swarm.buffer[wisp.slot + 15])
				dry += int(not life._is_wet(at.x, at.z))
				on_road += int(Terrain.sample_biome_weights(at.x, at.z).r > 0.1)
	check(low >= 0.12 and high <= 0.48, "hangs %.2f to %.2f m over the water" % [low, high])
	check(thickest > 0.1 and thickest <= 0.18, "never thicker than %.2f" % thickest)
	check(dry == 0, "keeps to the water")
	check(on_road == 0, "keeps off the roads")
	var on_bridge := 0
	for home in swarm.homes:
		for bridge in Data.BRIDGES:
			var local := Data.on_bridge(bridge, home.x, home.z).abs()
			on_bridge += int(local.x < bridge.span * 0.5 and local.y < bridge.width * 0.5)
	check(on_bridge == 0, "keeps off the bridges")


func _streaming() -> void:
	title("streaming")
	var beyond := 0
	for stop in stops("mist") + stops("fireflies"):
		life.step(TICK, stop)
		for kind in Ambience.KINDS:
			for spot in life.shown(kind):
				beyond += int(spot.distance_to(stop) > Ambience.ACTIVE_RADIUS)
		note("%s: %s" % [Vector2(stop.x, stop.z), life.get_stats().awake])
	check(beyond == 0, "nothing shows beyond %d m" % Ambience.ACTIVE_RADIUS)
	life.step(TICK, FAR_AWAY)
	var left := 0
	for kind in Ambience.KINDS:
		var swarm: Ambience.Swarm = life._swarms[kind]
		left += int(swarm.node.visible) + swarm.awake.size()
	check(left == 0, "all four are hidden in the far corner")

	# Walking away must leave nobody frozen in the buffer.
	for k in 80:
		life.step(TICK, on_ground(Vector2(-178.0 + k * 3.0, -162.0)))
	var frozen := 0
	for kind in Ambience.KINDS:
		var swarm: Ambience.Swarm = life._swarms[kind]
		for mote in swarm.members:
			frozen += int(not mote.is_awake and (swarm.buffer[mote.slot] != 0.0 or swarm.buffer[mote.slot + 8] != 0.0))
	check(frozen == 0, "those left behind are scaled to nothing")


func _sound() -> void:
	title("sound")
	for player: Node in [life.wind_player, life.water_player, life.ember_player]:
		var wav: AudioStreamWAV = player.stream
		var pcm := wav.data
		var count := pcm.size() / 2
		var peak := 0
		var sum := 0.0
		var biggest_step := 0
		var last := pcm.decode_s16(0)
		for i in count:
			var value := pcm.decode_s16(i * 2)
			peak = maxi(peak, absi(value))
			sum += value * value
			biggest_step = maxi(biggest_step, absi(value - last))
			last = value
		var seam := absi(pcm.decode_s16(0) - last)
		var level := linear_to_db(sqrt(sum / count) / 32767.0)
		check(wav.mix_rate == 22050 and wav.format == AudioStreamWAV.FORMAT_16_BITS and not wav.stereo
				and wav.loop_mode == AudioStreamWAV.LOOP_FORWARD and wav.loop_end == count and count == 66150,
				"%s loops %.1f s of 16-bit mono" % [player.name, float(count) / wav.mix_rate])
		check(peak > 1500 and peak < 32000, "      peaks at %.2f, %.0f dB on average" % [peak / 32767.0, level])
		check(seam <= biggest_step, "      no click at the seam (%d, up to %d inside)" % [seam, biggest_step])

	var stop := on_ground(Data.get_poi("thornhold_camp").center)
	life.step(TICK, stop, 0.0)
	var wind := life.wind_player.volume_db
	var water := life.water_player.volume_db
	life.step(TICK, stop, 1.0)
	check(is_equal_approx(wind, -22.0) and is_equal_approx(wind - life.wind_player.volume_db, 5.0), "first person lowers the wind by 5 dB")
	check(is_equal_approx(water, -18.0) and is_equal_approx(water - life.water_player.volume_db, 5.0), "and the river too")
	life.step(TICK, stop, 0.0)
	check(is_equal_approx(life.wind_player.volume_db, wind), "and lets them rise again")

	for k in 300:
		life.step(TICK, stop)
	var ember := life.ember_player.position
	check(Vector2(ember.x, ember.z).distance_to(Vector2(stop.x, stop.z)) < 10.0, "the crackle comes from the camp's own fire")
	var unlit := Ambience.HEARTHS.filter(func(hearth: Vector2) -> bool:
		return not world.lamps.any(func(lamp: World.Lamp) -> bool: return lamp.is_flame and Vector2(lamp.pos.x, lamp.pos.z).distance_to(hearth) < 0.5))
	check(unlit.is_empty(), "every hearth is a fire in the world %s" % [unlit])

	for id: String in ["blightmire", "stilt_coven"]:
		var camp := on_ground(Data.get_poi(id).center)
		life.step(TICK, camp)
		var shore := life.water_player.position
		check(shore.distance_to(camp) < 55.0 and is_equal_approx(shore.y, Data.LEVEL_BOG)
				and Terrain.sample_height(shore.x, shore.z) < shore.y,
				"%s murmur lands on open water after a warp" % id)

	var bank := on_ground(Vector2(-58, 20))
	for k in 300:
		life.step(TICK, bank)
	var murmur := life.water_player.position
	check(murmur.distance_to(bank) < 12.0, "the river is heard close by its bank (%.1f m)" % murmur.distance_to(bank))
	var fastest := 0.0
	for k in 300:
		life.step(TICK, bank + Vector3(-k * 0.1, 0.0, k * 0.05))
		fastest = maxf(fastest, life.water_player.position.distance_to(murmur))
		murmur = life.water_player.position
	check(fastest < 1.0, "and follows without jumping (%.2f m a tick)" % fastest)

	check(not life.wind_player.playing and not life.water_player.playing and not life.ember_player.playing, "silent without a sound card")
	life.mute_audio(true)
	life.step(TICK, bank, 1.0)
	check(life.get_stats().muted and life.wind_player.volume_db <= -80.0 and life.water_player.volume_db <= -80.0
			and life.ember_player.volume_db <= -80.0, "all three stay muted through a camera change")
	life.mute_audio(false)
	check(not life.get_stats().muted and is_equal_approx(life.wind_player.volume_db, -27.0)
			and is_equal_approx(life.water_player.volume_db, -23.0) and is_equal_approx(life.ember_player.volume_db, -24.0),
			"unmuting restores first-person levels")


func _reveal() -> void:
	title("reveal")
	var swarm: Ambience.Swarm = life._swarms["fireflies"]
	var stop := on_ground(Data.get_poi("crystal_quarry").center)
	life.step(TICK, stop)
	var before := swarm.buffer.duplicate()
	var cyan := 0
	for fly in swarm.members:
		cyan += int(fly.color == Ambience.CYAN)
	check(cyan * 4 == COUNTS.fireflies, "%d of %d are cyan, the rest gold" % [cyan, COUNTS.fireflies])
	var biggest := 0.0
	var last := color_of(before, 0)
	for k in 55:
		life.set_reveal(k / 54.0)
		life.step(0.0, stop)
		var now := color_of(swarm.buffer, 0)
		biggest = maxf(biggest, maxf(absf(now.r - last.r), maxf(absf(now.g - last.g), absf(now.b - last.b))))
		last = now
	check(biggest < 0.03, "colours turn smoothly (%.3f a tick at most)" % biggest)
	var greener := 0
	for fly in swarm.members:
		var from := color_of(before, fly.slot)
		var to := color_of(swarm.buffer, fly.slot)
		greener += int(distance(to, Ambience.PHOSPHOR) < distance(from, Ambience.PHOSPHOR) * 0.4)
	check(greener == COUNTS.fireflies, "all lean to phosphor green (%d)" % greener)
	life.set_reveal(0.0)
	life.step(0.0, stop)
	var same := true
	for i in before.size():
		same = same and is_equal_approx(before[i], swarm.buffer[i])
	check(same, "and go back exactly")


func _cost() -> void:
	title("cost")
	var worst := 0.0
	var total := 0.0
	var routes := stops("mist")
	for stop in stops("fireflies"):
		if not routes.has(stop):
			routes.append(stop)
	for stop in routes:
		life.step(TICK, stop)
		var began := Time.get_ticks_usec()
		for k in 300:
			# Walks a little, so the waking up is counted too.
			life.step(TICK, stop + Vector3(k * 0.1, 0.0, 0.0), 0.5)
		var spent := (Time.get_ticks_usec() - began) / 300.0
		total += spent
		worst = maxf(worst, spent)
		note("%s: %.0f us a tick, awake %s" % [Vector2(stop.x, stop.z), spent, life.get_stats().awake])
	check(worst < STEP_LIMIT_US, "the busiest place averages %.0f us a tick" % worst)
	var mean := total / routes.size()
	check(worst < 350.0, "average %.0f us a tick across all walks, each walk under 350 us" % mean)


func _same_again() -> void:
	title("same layout every time")
	var twin := Ambience.new()
	root.add_child(twin)
	twin.setup(terrain, lamps)
	var same := true
	for kind in Ambience.KINDS:
		same = same and twin._swarms[kind].homes == life._swarms[kind].homes
	check(same, "a second build matches the first")
	twin.free()
	var bare := Ambience.new()
	bare.setup(terrain)
	bare.step(TICK, on_ground(Data.get_poi("stilt_coven").center), 1.0)
	check(bare.get_stats().moths == 75 and bare.get_stats().awake.moths > 0, "builds without lamps, and outside the tree")
	for kind: String in ["fireflies", "petals", "mist"]:
		check(bare._swarms[kind].homes == life._swarms[kind].homes, "%s layout is independent of supplied lamps" % kind)
	bare.free()


func spot_of(swarm: Ambience.Swarm, mote: Ambience.Mote) -> Vector3:
	return Vector3(swarm.buffer[mote.slot + 3], swarm.buffer[mote.slot + 7], swarm.buffer[mote.slot + 11])


func color_of(buffer: PackedFloat32Array, slot: int) -> Color:
	return Color(buffer[slot + 12], buffer[slot + 13], buffer[slot + 14], buffer[slot + 15])


func distance(a: Color, b: Color) -> float:
	return Vector3(a.r - b.r, a.g - b.g, a.b - b.b).length()
