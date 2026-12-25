extends SceneTree
## Plays the bench without a window and measures both rigs. Lines marked "ok" and
## "FAIL" are requirements; the rest are measurements for the comparison.
##
##   godot --headless --path game --script res://rig_bench/tests/verify_rig_bench.gd
##
## The headless renderer draws nothing, so nothing here judges how it looks.

const Bench := preload("res://rig_bench/scripts/bench_main.gd")
const Stage := preload("res://rig_bench/scripts/bench_stage.gd")
const Kinematics := preload("res://rig_bench/scripts/wizard_kinematics.gd")
const Design := preload("res://rig_bench/scripts/wizard_design.gd")
const Layers := preload("res://rig_bench/scripts/wizard_layers_2d.gd")
const RigA := preload("res://rig_bench/scripts/rig_a_layered_2d.gd")
const RigB := preload("res://rig_bench/scripts/rig_b_illustrated_3d.gd")
const WizardMesh := preload("res://rig_bench/scripts/wizard_mesh_3d.gd")

const DT := 1.0 / 60.0
const WALK := Vector2(Kinematics.WALK_SPEED, 0.0)
const SOLE_TOLERANCE := 0.005

var bench: Bench
var failed := 0


func _initialize() -> void:
	create_timer(240.0).timeout.connect(func() -> void:
		print("FAIL  timed out")
		quit(1))
	_run.call_deferred()


func check(ok: bool, what: String) -> void:
	print(("ok    " if ok else "FAIL  ") + what)
	if not ok:
		failed += 1


func note(what: String) -> void:
	print("      " + what)


func title(what: String) -> void:
	print("\n== " + what)


func key(code: Key) -> void:
	for down: bool in [true, false]:
		var e := InputEventKey.new()
		e.keycode = code
		e.physical_keycode = code
		e.pressed = down
		root.push_input(e)


func camera(preset: int) -> Basis:
	return Basis.from_euler(Vector3(deg_to_rad(Bench.CAMERAS[preset][2]), deg_to_rad(Bench.CAMERAS[preset][1]), 0.0))


func _run() -> void:
	_loading()
	bench = (load("res://rig_bench/rig_bench.tscn") as PackedScene).instantiate()
	root.add_child(bench)
	bench.set_physics_process(false)
	await process_frame
	_models()
	_turnaround()
	_walk_by()
	_kinematics()
	_ramp()
	_controls_and_demo()
	_crowds()
	print("\n%s" % ("ALL CHECKS PASSED" if failed == 0 else "%d CHECKS FAILED" % failed))
	bench.queue_free()
	await process_frame
	quit(1 if failed else 0)


# --------------------------------------------------------------------- loading

func _loading() -> void:
	title("Load and parse")
	for file: String in ["spring_dynamics", "wizard_design", "wizard_kinematics", "wizard_layers_2d", "rig_a_layered_2d",
			"wizard_mesh_3d", "rig_b_illustrated_3d", "bench_stage", "bench_main"]:
		var script := load("res://rig_bench/scripts/%s.gd" % file) as GDScript
		check(script != null and script.can_instantiate(), "%s.gd" % file)
	# A shader that fails to compile reports no uniforms, headless included.
	for want: Array in [["toon_ink_3d", 8], ["ink_outline_hull", 3], ["stipple_post", 3]]:
		var shader := load("res://rig_bench/shaders/%s.gdshader" % want[0]) as Shader
		var found := 0
		if shader != null:
			for u in shader.get_shader_uniform_list():
				if u.name != "screen_tex":
					found += 1
		check(found == want[1], "%s.gdshader compiles, %d uniforms" % [want[0], found])
	check(ProjectSettings.get_setting("application/run/main_scene") == "res://rig_bench/rig_bench.tscn", "main scene is the bench")
	check(ProjectSettings.get_setting("display/window/size/viewport_width") == 1280
		and ProjectSettings.get_setting("display/window/size/viewport_height") == 720
		and ProjectSettings.get_setting("display/window/stretch/mode") == "canvas_items"
		and ProjectSettings.get_setting("display/window/stretch/aspect") == "expand", "1280x720, canvas_items, expand")
	check("Forward Plus" in ProjectSettings.get_setting("application/config/features"), "Forward Plus")


func _models() -> void:
	title("Model sanity")
	var tris := bench.rig_b.wizard.triangle_count()
	check(tris >= 900 and tris <= 1400, "Rig B wizard is %d triangles (900 to 1400)" % tris)
	var list: Array[String] = []
	var wrong := 0
	var hollow := 0
	for m in bench.rig_b.wizard.mesh_instances():
		var arrays := m.mesh.surface_get_arrays(0)
		var p: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var n: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
		var idx: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
		list.append("%s %d" % [m.name, idx.size() / 3])
		# Neighbouring faces must run their shared edge in opposite directions, and
		# the whole must enclose a positive volume.
		var edges := {}
		var volume := 0.0
		for t in range(0, idx.size(), 3):
			var v: Array[int] = [idx[t], idx[t + 1], idx[t + 2]]
			var out := (p[v[2]] - p[v[0]]).cross(p[v[1]] - p[v[0]])
			volume += p[v[0]].dot(p[v[2]].cross(p[v[1]]))
			if maxf(out.dot(n[v[0]]), maxf(out.dot(n[v[1]]), out.dot(n[v[2]]))) < 0.0:
				wrong += 1
			for e in 3:
				var edge := [p[v[e]].snappedf(1e-5), p[v[(e + 1) % 3]].snappedf(1e-5)]
				wrong += int(edges.has(edge))
				edges[edge] = true
		hollow += int(volume <= 0.0)
	note(", ".join(list))
	check(wrong == 0 and hollow == 0, "every Rig B face winds outward (%d wrong, %d pieces inside out)" % [wrong, hollow])

	var worst := 0.0
	for v in bench.stage.ramp.mesh.get_faces():
		if v.y > 0.0:
			worst = maxf(worst, absf(v.y - Stage.get_ground_height(v.x, v.z)))
	check(worst < 1e-4, "ramp mesh matches get_ground_height (%.6f m)" % worst)
	var angle := rad_to_deg(atan(Stage.get_ground_height(3.0, 0.0) / (3.0 - Stage.RAMP_START)))
	check(absf(angle - 15.0) < 1e-3 and is_equal_approx(Stage.get_ground_height(7.0, 0.0), 1.1),
		"ramp is %.2f degrees and tops out at %.2f m from x = %.3f" % [angle, Stage.get_ground_height(7.0, 0.0), Stage.ramp_end()])


# -------------------------------------------------------------- 1. turnaround

## Eyes with a clear line to the camera, out of two.
func eyes_seen(rig: RigB, toward: Vector3) -> int:
	var tris := PackedVector3Array()
	for m in rig.wizard.mesh_instances():
		if m == rig.wizard.eyes or m == rig.wizard.crystal:
			continue
		var place := rig.wizard.global_transform.affine_inverse() * m.global_transform
		for v in m.mesh.get_faces():
			tris.append(place * v)
	var seen := 0
	for side: float in [-1.0, 1.0]:
		var a := side * Design.EYE_ANGLE
		var out := Vector3(sin(a), 0.0, cos(a))
		var eye := rig.wizard.head.transform * (out * (Design.FACE_R + 0.004) + Vector3.UP * (Design.EYE_Y - Design.HEAD_Y))
		if (rig.wizard.head.basis * out).dot(toward) < 0.1:
			continue
		var clear := true
		for t in range(0, tris.size(), 3):
			if Geometry3D.ray_intersects_triangle(eye + toward * 0.004, toward, tris[t], tris[t + 1], tris[t + 2]) != null:
				clear = false
				break
		if clear:
			seen += 1
	return seen


func _turnaround() -> void:
	title("Check 1: turnaround, 0 to 360 degrees by 5")
	var a := bench.rig_a
	var b := bench.rig_b
	var k := Kinematics.new()
	var cam := camera(0)
	b.set_pose_rate(60)
	k.teleport(0.0, 0.0, 0.0)
	a.apply(k, cam, DT)
	b.apply(k, cam, DT)
	var snaps0 := a.snap_count
	var flips0 := a.staff_flips
	var mesh0: Mesh = b.wizard.cloak.mesh
	var ax := a.pose.grip.x
	var bx := b.crystal_position().dot(a.plane_right)
	var jump_a := 0.0
	var jump_b := 0.0
	var pops_a := 0
	var pops_b := 0
	var meshes_changed := 0
	var order_wrong := 0
	var moon_a := 0
	var moon_b := 0
	var moon_mirrored := 0
	var eyes_ok := true
	var rear_moon := true
	var snap_at: Array[int] = []
	# The farthest a rigid staff can move across the screen in one 5 degree turn.
	var limit := Vector2(Design.HAND.x, Design.HAND.z).length() * 2.0 * sin(deg_to_rad(2.5)) * 1.05
	for deg in range(5, 361, 5):
		k.teleport(0.0, 0.0, wrapf(deg_to_rad(deg), -PI, PI))
		var before := a.snap_count
		a.apply(k, cam, DT)
		b.apply(k, cam, DT)
		if a.snap_count != before:
			snap_at.append(deg)
		if b.wizard.cloak.mesh != mesh0:
			meshes_changed += 1
		var ax2 := a.pose.grip.x
		var bx2 := b.crystal_position().dot(a.plane_right)
		jump_a = maxf(jump_a, absf(ax2 - ax))
		jump_b = maxf(jump_b, absf(bx2 - bx))
		pops_a += int(absf(ax2 - ax) > limit)
		pops_b += int(absf(bx2 - bx) > limit)
		ax = ax2
		bx = bx2
		var turn := Basis(Vector3.UP, k.yaw)
		order_wrong += int(((turn * Design.HAND).dot(a.plane_toward) > 0.0) != Layers.staff_in_front(a.view))
		var on_a := Layers.cloak_geo(a.view).moon_tris > 0
		moon_a += int(on_a)
		moon_mirrored += int(on_a and a.view > 4)
		moon_b += int((turn * Vector3(sin(Design.MOON_ANGLE), 0.0, cos(Design.MOON_ANGLE))).dot(a.plane_toward) > 0.16)
		if absi(deg - 180) <= 45:
			rear_moon = rear_moon and on_a
		if deg <= 45 or deg >= 315:
			eyes_ok = eyes_ok and not Layers.eyes_geo(a.view).idx.is_empty()
	check(a.snap_count - snaps0 > 0, "Rig A changes drawing %d times per turn, at %s" % [a.snap_count - snaps0, snap_at])
	check(meshes_changed == 0 and pops_b == 0, "Rig B changes drawing 0 times and never jumps")
	note("staff sideways move per 5 degrees: A up to %.3f m with %d pops, B up to %.3f m with %d pops (rigid limit %.3f m)" % [
		jump_a, pops_a, jump_b, pops_b, limit])
	check(a.staff_flips - flips0 == 2, "Rig A staff goes behind once and in front once")
	note("staff layer order disagrees with true depth on %d of 72 headings (B uses the depth buffer)" % order_wrong)
	check(rear_moon, "moon shows on every Rig A heading within 45 degrees of the rear")
	check(moon_b > 0, "moon faces the camera on Rig B rear headings")
	note("moon in view on %d of 72 headings for A, %d for B; A draws it mirrored on %d" % [moon_a, moon_b, moon_mirrored])
	check(eyes_ok, "Rig A eyes show within 45 degrees of the front")
	for preset in 3:
		cam = camera(preset)
		var seen: Array[int] = []
		for deg: int in [-60, -45, -30, 0, 30, 45, 60]:
			k.teleport(0.0, 0.0, deg_to_rad(deg + Bench.CAMERAS[preset][1]))
			b.apply(k, cam, DT)
			seen.append(eyes_seen(b, cam.z))
		check(seen[3] == 2 and seen[1] > 0 and seen[5] > 0,
			"Rig B eyes clear of brim and cloak, %s: %s at -60 -45 -30 0 30 45 60" % [Bench.CAMERAS[preset][0], seen])


# ---------------------------------------------------------------- 2. walk-by

## Where lantern light gathers on the cloak: screen-right metres from its middle.
func lit_side_a(rig: RigA, k: Kinematics, lamp: Vector3) -> float:
	var g := Layers.cloak_geo(rig.view)
	var sum := 0.0
	var weight := 0.0
	for i in g.pts.size():
		var p := rig.pose.cloak * g.pts[i]
		var at := k.ground_pos + rig.plane_right * p.x + Vector3.UP * p.y
		var n := rig.plane_right * g.nrm[i].x + Vector3.UP * g.nrm[i].y + rig.plane_toward * g.nrm[i].z
		var w := maxf(0.0, n.dot((lamp - at).normalized()))
		sum += w * g.pts[i].x
		weight += w
	return sum / weight if weight > 0.001 else 0.0


func lit_side_b(rig: RigB, k: Kinematics, lamp: Vector3, right: Vector3, toward: Vector3) -> float:
	var arrays := rig.wizard.cloak.mesh.surface_get_arrays(0)
	var p: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
	var n: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
	var sum := 0.0
	var weight := 0.0
	var turn := Basis(Vector3.UP, k.yaw)
	for i in p.size():
		var normal := turn * n[i]
		if normal.dot(toward) <= 0.0:
			continue
		var at := k.ground_pos + rig.wizard.cloak.transform * p[i]
		var w := maxf(0.0, normal.dot((lamp - at).normalized()))
		sum += w * (turn * p[i]).dot(right)
		weight += w
	return sum / weight if weight > 0.001 else 0.0


## Points on the camera side of Rig B's cloak that both lights reach at once.
func lit_by_both(rig: RigB, k: Kinematics, lamp: Vector3, toward: Vector3) -> int:
	var arrays := rig.wizard.cloak.mesh.surface_get_arrays(0)
	var p: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
	var n: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
	var turn := Basis(Vector3.UP, k.yaw)
	var count := 0
	for i in p.size():
		var normal := turn * n[i]
		var at := k.ground_pos + rig.wizard.cloak.transform * p[i]
		var to_lamp := lamp - at
		var to_crystal := rig.crystal_light.position - at
		count += int(normal.dot(toward) > 0.0 and normal.dot(to_lamp) > 0.0 and normal.dot(to_crystal) > 0.0
			and to_lamp.length() < bench.stage.lantern_light.omni_range and to_crystal.length() < rig.crystal_light.omni_range)
	return count


func _walk_by() -> void:
	title("Check 2: dual-light walk-by")
	var a := bench.rig_a
	var b := bench.rig_b
	var m := a.quad.material_override as StandardMaterial3D
	check(a.diffuse_viewport.size == Vector2i(256, 256) and a.normal_viewport.size == Vector2i(256, 256),
		"Rig A draws two 256x256 SubViewports")
	check(m.normal_enabled and m.normal_texture is ViewportTexture and m.albedo_texture is ViewportTexture
		and a.normals.mode == Layers.Mode.NORMAL, "Rig A is lit through its normal-map viewport")
	check(m.transparency == BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR and m.billboard_mode == BaseMaterial3D.BILLBOARD_FIXED_Y,
		"Rig A is alpha scissored on an upright billboard")
	check(a.quad.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_ON, "Rig A casts a shadow")
	var same := true
	var parts := 0
	for part in a.diffuse.find_children("*", "", true, false):
		if part is Layers.Part:
			var twin := a.normals.get_node_or_null(a.diffuse.get_path_to(part)) as Layers.Part
			parts += 1
			same = same and twin != null and twin.geo == part.geo \
				and twin.get_global_transform().is_equal_approx(part.get_global_transform())
	check(same and parts > 0, "ink and normal layers share shape and pose in all %d parts" % parts)
	var off := 0.0
	for c in Layers.cloak_geo(4).normal_colours(0.0):
		off = maxf(off, absf(Vector3(c.r * 2.0 - 1.0, c.g * 2.0 - 1.0, c.b * 2.0 - 1.0).length() - 1.0))
	check(off < 0.02, "encoded normals are unit length (worst error %.4f)" % off)

	var hulls := 0
	var shaded := 0
	for n in b.wizard.mesh_instances():
		var s := n.mesh.surface_get_material(0) as ShaderMaterial
		shaded += int(s.shader == WizardMesh.TOON and n.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_ON)
		hulls += int(s.next_pass is ShaderMaterial and s.next_pass.shader == WizardMesh.OUTLINE)
	var pieces := b.wizard.mesh_instances().size()
	check(hulls >= pieces - 2, "%d of %d Rig B pieces carry the ink hull as next_pass" % [hulls, pieces])
	check(shaded >= pieces - 2 and b.wizard.cloak.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_ON,
		"%d of %d Rig B pieces use the toon shader and cast shadows" % [shaded, pieces])
	check(bench.stage.lantern_light.shadow_enabled and bench.stage.moon.shadow_enabled, "lantern and moon cast shadows")

	# The pair walk 1.7 m apart, so each passes the lantern at its own time.
	bench.camera_preset = 0
	bench.demo_on = false
	bench.reset()
	b.set_pose_rate(60)
	var near := {a = INF, b = INF}
	var most := {a = -INF, b = -INF}
	var least := {a = INF, b = INF}
	var flips := {a = 0, b = 0}
	var last := {a = 0.0, b = 0.0}
	var sliver := INF
	var widest := 0.0
	var swing := Vector2(INF, -INF)
	var shared := 0
	var shared_ticks := 0
	for t in 125:
		bench.stage.step(DT)
		bench.step_pair(DT, WALK)
		var lamp := bench.stage.lantern_position()
		swing = Vector2(minf(swing.x, lamp.x), maxf(swing.y, lamp.x))
		var flat := lamp - bench.kin_a.ground_pos
		flat.y = 0.0
		var width := absf(flat.normalized().dot(a.plane_toward))
		sliver = minf(sliver, width)
		widest = maxf(widest, width)
		near.a = minf(near.a, a.crystal_light.position.distance_to(lamp))
		near.b = minf(near.b, b.crystal_light.position.distance_to(lamp))
		var both := lit_by_both(b, bench.kin_b, lamp, a.plane_toward)
		shared = maxi(shared, both)
		shared_ticks += int(both > 0)
		var gathered := {a = lit_side_a(a, bench.kin_a, lamp),
			b = lit_side_b(b, bench.kin_b, lamp, a.plane_right, a.plane_toward)}
		for r: String in ["a", "b"]:
			most[r] = maxf(most[r], gathered[r])
			least[r] = minf(least[r], gathered[r])
			if gathered[r] * last[r] < 0.0:
				flips[r] += 1
			if gathered[r] != 0.0:
				last[r] = gathered[r]
	check(near.a < bench.stage.lantern_light.omni_range and near.b < bench.stage.lantern_light.omni_range and shared > 0,
		"cyan and amber light the cloak together on %d of 125 ticks (up to %d points)" % [shared_ticks, shared])
	note("crystal to lantern, closest: %.2f m (A), %.2f m (B)" % [near.a, near.b])
	for r: String in ["a", "b"]:
		check(most[r] > 0.03 and least[r] < -0.03 and last[r] < 0.0,
			"Rig %s lit side crosses the cloak as the lantern passes: %+.3f to %+.3f m, %d crossing(s)" % [
			r.to_upper(), most[r], least[r], flips[r]])
	note("lantern swings %.2f m; lantern shadow of Rig A's flat plane runs %.0f%% to %.0f%% of the drawing's width" % [
		swing.y - swing.x, sliver * 100.0, widest * 100.0])
	var to_moon := bench.stage.moon.global_basis.z
	to_moon.y = 0.0
	for preset in 3:
		var toward := camera(preset).z
		toward.y = 0.0
		note("moon shadow width of Rig A from %s: %.0f%%" % [Bench.CAMERAS[preset][0],
			absf(to_moon.normalized().dot(toward.normalized())) * 100.0])


# ------------------------------------------------------------- 3. kinematics

func _kinematics() -> void:
	title("Check 3: kinematics at 2.4 m/s")
	for preset in 3:
		_bob(preset)
	_stop_and_idle()
	_pose_clock()
	_foot_plant()


func _bob(preset: int) -> void:
	var k := Kinematics.new()
	k.bob_preset = preset
	k.teleport(0.0, 0.0, PI * 0.5)
	for t in 100:
		k.step(DT, WALK)
	var held := 0.0
	var holds := 0
	var peak := 0.0
	var slow := 0
	var rise := Vector2(INF, -INF)
	var reach := Vector2(INF, -INF)
	var low_phase := 0.0
	var steps := k.step_count
	const TICKS := 200
	for t in TICKS:
		k.step(DT, WALK)
		var speed := k.head_velocity.x
		# Leave out the tick that straddles the thrust's end.
		if k.is_holding() and k.foot_phase > Kinematics.CADENCE * DT:
			held += absf(speed)
			holds += 1
		peak = maxf(peak, speed)
		slow += int(speed < 1.2)
		if k.bob_y < rise.x:
			low_phase = k.foot_phase
		rise = Vector2(minf(rise.x, k.bob_y), maxf(rise.y, k.bob_y))
		reach = Vector2(minf(reach.x, k.head_local_offset), maxf(reach.y, k.head_local_offset))
	steps = k.step_count - steps
	held /= maxi(holds, 1)
	# A sine of the same reach and rhythm: it cannot rest and then snap.
	var sine_slow := 0
	var sine_peak := 0.0
	for t in TICKS:
		var v := 2.4 + (reach.y - reach.x) * 0.5 * TAU * Kinematics.CADENCE * cos(TAU * Kinematics.CADENCE * t * DT)
		sine_slow += int(v < 1.2)
		sine_peak = maxf(sine_peak, v)
	var duty := float(slow) / TICKS
	var surge := (peak - 2.4) / (2.4 - held)
	note("%s: hold %.2f m/s, thrust peak %.2f m/s (%.2fx body), thrust:hold %.0f:1, head reach %.3f m, bounce %.3f m" % [
		Kinematics.BOB_NAMES[preset], held, peak, peak / 2.4, peak / maxf(held, 0.001), reach.y - reach.x, rise.y - rise.x])
	note("    under half body speed %.0f%% of the time (sine %.0f%%); surge is %.2fx the dip (sine 1.00x, peak %.2f m/s)" % [
		duty * 100.0, 100.0 * sine_slow / TICKS, surge, sine_peak])
	check(rise.y - rise.x > 0.01 and (low_phase < 0.08 or low_phase > 0.92), "    head dips at footfall (phase %.2f)" % low_phase)
	if preset == 1:
		check(steps == 8, "8 steps in 200 ticks is 2.4 steps per second")
		check(held < 0.25 * 2.4 and peak > 2.0 * 2.4, "Standard holds near zero and thrusts past twice body speed")
		check(surge > 1.3 and duty > 0.5, "the bob is a hold and snap, not a sine")


func _stop_and_idle() -> void:
	var k := Kinematics.new()
	k.teleport(0.0, 0.0, PI * 0.5)
	var skate := 0.0
	var feet := k.foot_pos.duplicate()
	var planted := k.foot_planted.duplicate()
	for t in 240:
		k.step(DT, WALK)
		for i in 2:
			if planted[i] and k.foot_planted[i]:
				skate = maxf(skate, k.foot_pos[i].distance_to(feet[i]))
		feet = k.foot_pos.duplicate()
		planted = k.foot_planted.duplicate()
	# Stop at the worst moment, mid-thrust.
	for t in 60:
		if absf(k.foot_phase - 0.80) <= 0.03:
			break
		k.step(DT, WALK)
	feet = k.foot_pos.duplicate()
	planted = k.foot_planted.duplicate()
	var stop := k.ground_pos
	var drift := 0.0
	var feet_done := 0.0
	var peaks := {hat = 0.0, cloak = 0.0, staff = 0.0}
	var settled := {hat = 0.0, cloak = 0.0, staff = 0.0}
	var late := {hat = 0.0, cloak = 0.0, staff = 0.0}
	var swings := {hat = 0, cloak = 0, staff = 0}
	var last := {hat = 0.0, cloak = 0.0, staff = 0.0}
	for t in 180:
		k.step(DT, Vector2.ZERO)
		drift = maxf(drift, k.ground_pos.distance_to(stop))
		for i in 2:
			if planted[i] and k.foot_planted[i]:
				skate = maxf(skate, k.foot_pos[i].distance_to(feet[i]))
			if not k.foot_planted[i]:
				feet_done = (t + 1) * DT
		feet = k.foot_pos.duplicate()
		planted = k.foot_planted.duplicate()
		var lean := {hat = k.hat_tip_lean.x, cloak = k.cloak_sway.x, staff = k.staff_lag.x}
		for part: String in lean:
			peaks[part] = maxf(peaks[part], absf(lean[part]))
			if absf(lean[part]) > 0.01:
				settled[part] = (t + 1) * DT
			if t > 120:
				late[part] = maxf(late[part], absf(lean[part]))
			if lean[part] * last[part] < 0.0 and absf(lean[part] - last[part]) > 0.0005:
				swings[part] += 1
			last[part] = lean[part]
	check(drift == 0.0, "ground position stops on the same tick (drift %.4f m)" % drift)
	check(skate < 1e-5, "planted feet never slide, walking or stopping (%.6f m)" % skate)
	note("last foot is down %.2f s after the stop" % feet_done)
	for part: String in peaks:
		check(late[part] < 0.005 and swings[part] <= 6 and peaks[part] < Kinematics.MAX_LEAN,
			"%s settles: peak %.1f deg, under 0.6 deg after %.2f s, %d swings through centre" % [
			part, rad_to_deg(peaks[part]), settled[part], swings[part]])

	var breath := Vector2(INF, -INF)
	var blinks := 0
	var shut := false
	for t in 600:
		k.step(DT, Vector2.ZERO)
		breath = Vector2(minf(breath.x, k.breath_offset), maxf(breath.y, k.breath_offset))
		if k.blink_amount > 0.8 and not shut:
			blinks += 1
		shut = k.blink_amount > 0.8
	check(breath.y - breath.x > 0.008 and blinks >= 2, "idle breathes %.1f mm and blinks %d times in 10 s" % [
		(breath.y - breath.x) * 1000.0, blinks])


func _pose_clock() -> void:
	var k := Kinematics.new()
	var b := bench.rig_b
	for fps in RigB.POSE_RATES:
		k.teleport(0.0, 0.0, PI * 0.5)
		b.set_pose_rate(fps)
		b.apply(k, Basis.IDENTITY, DT)
		var poses := b.pose_updates
		var at := b.wizard.position
		var leap := 0.0
		for t in 60:
			k.step(DT, WALK)
			b.apply(k, Basis.IDENTITY, DT)
			leap = maxf(leap, b.wizard.position.distance_to(at))
			at = b.wizard.position
		poses = b.pose_updates - poses
		check(absi(poses - fps) <= 1, "Rig B at %d fps takes %d poses in a second; body moves up to %.3f m per pose" % [fps, poses, leap])
	b.set_pose_rate(60)


## How well each rig keeps a planted boot planted, by walking direction.
func _foot_plant() -> void:
	var a := bench.rig_a
	var b := bench.rig_b
	var cam := camera(0)
	for deg: int in [90, 45, 0]:
		var way := Vector2(sin(deg_to_rad(deg)), cos(deg_to_rad(deg))) * 2.4
		var k := Kinematics.new()
		k.teleport(0.0, 0.0, deg_to_rad(deg))
		for t in 60:
			k.step(DT, way)
		var slide_a := 0.0
		var slide_b := 0.0
		var from_a := Vector3.ZERO
		var from_b := Vector3.ZERO
		var was := false
		for t in 100:
			k.step(DT, way)
			a.apply(k, cam, DT)
			b.apply(k, cam, DT)
			var pa := a.sole_position(k, 0)
			var pb := b.wizard.position + b.wizard.boots[0].position
			if k.foot_planted[0] and not was:
				from_a = pa
				from_b = pb
			elif k.foot_planted[0]:
				slide_a = maxf(slide_a, pa.distance_to(from_a))
				slide_b = maxf(slide_b, pb.distance_to(from_b))
			was = k.foot_planted[0]
		var heading: String = {90: "across the screen", 45: "diagonally", 0: "toward the camera"}[deg]
		note("planted boot slides per step, walking %s: A %.3f m, B %.3f m" % [heading, slide_a, slide_b])
		check(slide_b < 1e-4, "Rig B boot stays planted")


# ------------------------------------------------------------------- 4. ramp

## Clear of both ramp creases by a cloak's width.
func on_one_surface(x: float) -> bool:
	return absf(x - Stage.RAMP_START) > 0.66 and absf(x - Stage.ramp_end()) > 0.66


func _ramp() -> void:
	title("Check 4: 15 degree ramp")
	for preset: int in [0, 2]:
		_climb(preset)
	note("one Rig A texel is %.2f mm, so its drawn sole edge is only good to %.2f mm" % [
		Layers.SPAN / Layers.TEXTURE_PX * 1000.0, Layers.SPAN / Layers.TEXTURE_PX * 500.0])
	for deg: int in [0, 5, 10, 15, 20, 30]:
		var c := RigA.slope_clearance(tan(deg_to_rad(deg)))
		note("Rig A plane on a %2d degree slope: quad corner %+.3f m, rigid hem %+.3f m, sheared hem %+.3f m" % [
			deg, c.quad_corner, c.hem_rigid, c.hem_sheared])
	note("a rigid upright plane would sink its hem past %.1f degrees" % rad_to_deg(atan(Design.HEM_Y / Design.HEM_R)))


func _climb(preset: int) -> void:
	var a := bench.rig_a
	var b := bench.rig_b
	var cam := camera(preset)
	var k := Kinematics.new()
	k.height_at = Stage.get_ground_height
	k.teleport(0.2, 0.0, PI * 0.5)
	b.set_pose_rate(60)
	var error_a := 0.0
	var error_b := 0.0
	var tread := 0.0
	var shadow := Vector2(INF, -INF)
	var skirt := 0.0
	var hem_a := INF
	var hem_b := INF
	var hem_a_x := 0.0
	var hem_b_x := 0.0
	var hem_b_face := INF
	var top := 0.0
	for t in 150:
		k.step(DT, WALK)
		a.apply(k, cam, DT)
		b.apply(k, cam, DT)
		top = maxf(top, k.ground_pos.y)
		for i in 2:
			if not k.foot_planted[i]:
				continue
			var pa := a.sole_position(k, i)
			var boot := Transform3D(b.wizard.boots[i].basis, b.wizard.position + b.wizard.boots[i].position)
			var pb := boot.origin
			error_a = maxf(error_a, absf(pa.y - Stage.get_ground_height(pa.x, pa.z)))
			error_b = maxf(error_b, absf(pb.y - Stage.get_ground_height(pb.x, pb.z)))
			if on_one_surface(pb.x) and on_one_surface(k.ground_pos.x):
				for end: float in [-0.09, 0.10]:
					var tip := boot * Vector3(0.0, 0.0, end)
					tread = maxf(tread, absf(tip.y - Stage.get_ground_height(tip.x, tip.z)))
		for rig: Node3D in [a, b]:
			var disc: MeshInstance3D = rig.contact_shadow
			var lift := disc.position.y - Stage.get_ground_height(disc.position.x, disc.position.z)
			shadow = Vector2(minf(shadow.x, lift), maxf(shadow.y, lift))
			if on_one_surface(k.ground_pos.x):
				for end: float in [-0.5, 0.5]:
					var rim := disc.transform * Vector3(end, 0.0, 0.0)
					skirt = maxf(skirt, absf(rim.y - Stage.get_ground_height(rim.x, rim.z)))
		for p in Layers.cloak_geo(a.view).pts:
			var q := a.pose.cloak * p
			var at := k.ground_pos + a.plane_right * q.x
			var gap := k.ground_pos.y + q.y - Stage.get_ground_height(at.x, at.z)
			if gap < hem_a:
				hem_a = gap
				hem_a_x = k.ground_pos.x
		if t % 5 == 0:
			for v in b.wizard.cloak.mesh.get_faces():
				var q := b.wizard.position + b.wizard.cloak.transform * v
				var gap := q.y - Stage.get_ground_height(q.x, q.z)
				if gap < hem_b:
					hem_b = gap
					hem_b_x = k.ground_pos.x
				if on_one_surface(k.ground_pos.x):
					hem_b_face = minf(hem_b_face, gap)
	note("camera: %s" % Bench.CAMERAS[preset][0])
	check(is_equal_approx(top, 1.1), "both rigs climb to %.3f m" % top)
	check(error_a <= SOLE_TOLERANCE, "Rig A planted sole error %.5f m" % error_a)
	check(error_b <= SOLE_TOLERANCE, "Rig B planted sole error %.5f m" % error_b)
	check(tread <= SOLE_TOLERANCE, "Rig B heel and toe error %.5f m on flat faces" % tread)
	check(shadow.x > 0.0 and shadow.y < 0.006, "contact shadows sit %.4f to %.4f m above ground, rim within %.4f m" % [
		shadow.x, shadow.y, skirt])
	note("lowest cloak point above ground: A %+.3f m at x = %.2f, B %+.3f m at x = %.2f (B %+.3f m away from the creases)" % [
		hem_a, hem_a_x, hem_b, hem_b_x, hem_b_face])


# ------------------------------------------------------------------ controls

func _controls_and_demo() -> void:
	title("Controls and demo loop")
	bench.set_stress(Bench.Stress.PAIR)
	bench.demo_on = false
	bench.reset()
	var cams: Array[int] = []
	for code: Key in [KEY_2, KEY_3, KEY_1]:
		key(code)
		cams.append(bench.camera_preset)
	check(cams == [1, 2, 0], "1, 2 and 3 pick the camera")
	var rates: Array[int] = []
	for i in 3:
		key(KEY_T)
		rates.append(bench.rig_b.pose_fps)
	check(rates == [12, 15, 60], "T cycles pose stepping %s" % [rates])
	var bobs: Array[int] = []
	for i in 3:
		key(KEY_B)
		bobs.append(bench.kin_b.bob_preset)
	check(bobs == [2, 0, 1] and bench.kin_a.bob_preset == 1, "B cycles the bob on both rigs")
	key(KEY_G)
	var post_on := bench.post.visible
	key(KEY_G)
	check(post_on and not bench.post.visible, "G toggles the stipple pass")
	key(KEY_H)
	var hidden := not bench.overlay.visible
	key(KEY_H)
	check(hidden and bench.overlay.visible, "H toggles telemetry")
	var zoom := bench.zoom
	for i in 3:
		key(KEY_E)
	bench.step(DT, Vector2.ZERO)
	var first := bench.zoom
	for i in 60:
		bench.step(DT, Vector2.ZERO)
	check(first < zoom and bench.zoom < first, "E zooms in smoothly, %.2f to %.2f to %.2f" % [zoom, first, bench.zoom])
	for i in 3:
		key(KEY_Q)
	var from := bench.centre
	for i in 30:
		bench.step(DT, Vector2.RIGHT)
	check(bench.centre.x - from.x > 1.0 and absf(bench.kin_b.ground_pos.x - bench.kin_a.ground_pos.x - 1.7) < 1e-3,
		"moving right carries both rigs together")
	key(KEY_R)
	check(bench.centre == Bench.START, "R resets")
	for i in 600:
		bench.step(DT, Vector2.LEFT)
	check(bench.kin_a.ground_pos.x >= -Stage.HALF, "the stage edge holds")
	bench.reset()

	key(KEY_SPACE)
	check(bench.demo_on, "Space starts the demo")
	var seen: Array[String] = []
	var high := Vector2.ZERO
	var far := -INF
	var finite := true
	var apart := 0.0
	var length := 0.0
	for part: Array in Bench.DEMO:
		length += part[1]
	for t in int(length / DT) - 3:
		bench.step(DT, Vector2.ZERO)
		var now: String = Bench.DEMO[bench.demo_stage][0]
		if seen.is_empty() or seen[-1] != now:
			seen.append(now)
		high = Vector2(maxf(high.x, bench.kin_a.ground_pos.y), maxf(high.y, bench.kin_b.ground_pos.y))
		far = maxf(far, bench.kin_b.ground_pos.x)
		apart = maxf(apart, absf(bench.kin_a.yaw - bench.kin_b.yaw) + absf(bench.kin_a.hat_tip_angle - bench.kin_b.hat_tip_angle)
			+ absf(bench.kin_a.head_local_offset - bench.kin_b.head_local_offset))
		finite = finite and bench.camera.position.is_finite() and bench.rig_a.crystal_light.position.is_finite() \
			and bench.rig_b.crystal_light.position.is_finite()
	check(seen.size() == 5, "demo plays %s in %.1f s" % [", ".join(seen), length])
	check(high.x > 1.099 and high.y > 1.099 and far < Stage.HALF, "both rigs finish on the landing (Rig B stops at x = %.2f)" % far)
	check(apart < 1e-4, "both rigs get identical motion (difference %.7f)" % apart)
	check(finite, "nothing went infinite")
	for i in 10:
		bench.step(DT, Vector2.ZERO)
	check(bench.demo_stage == 0, "demo loops")


# --------------------------------------------------------------- 5. 20 rigs

func count_nodes(n: Node) -> int:
	var total := 1
	for c in n.get_children(true):
		total += count_nodes(c)
	return total


func mean(values: Array[float]) -> float:
	var sum := 0.0
	for v in values:
		sum += v
	return sum / values.size()


func median(values: Array[float]) -> float:
	var sorted := values.duplicate()
	sorted.sort()
	return sorted[sorted.size() / 2]


func _crowds() -> void:
	title("Check 5: 20 instances")
	for which: int in [Bench.Stress.CROWD_A, Bench.Stress.CROWD_B]:
		key(KEY_M)
		check(bench.stress == which and bench.crowd.size() == 20, "M selects %s" % Bench.STRESS_NAMES[which])
		_measure_crowd(which == Bench.Stress.CROWD_A)
	key(KEY_M)
	check(bench.stress == Bench.Stress.PAIR and bench.crowd.is_empty() and bench.rig_a.visible, "M returns to 1v1")


func _measure_crowd(is_a: bool) -> void:
	var nodes := 0
	var viewports := 0
	var bytes := 0
	var surfaces := 0
	var tris := 0
	var hull_draws := 0
	var hull_tris := 0
	var canvas_parts := 0
	var canvas_tris := 0
	var lights := 0
	var kin_ms: Array[float] = []
	var rig_ms: Array[float] = []
	for i in 150:
		var t0 := Time.get_ticks_usec()
		bench.step_crowd_kinematics(DT)
		var t1 := Time.get_ticks_usec()
		bench.step_crowd_rigs(DT)
		var t2 := Time.get_ticks_usec()
		# The first 30 ticks warm up.
		if i >= 30:
			kin_ms.append((t1 - t0) / 1000.0)
			rig_ms.append((t2 - t1) / 1000.0)
	for rig in bench.crowd:
		nodes += count_nodes(rig)
		for n in rig.find_children("*", "", true, false):
			if n is SubViewport:
				viewports += 1
				bytes += n.size.x * n.size.y * 4
			elif n is OmniLight3D:
				lights += 1
			elif n is Layers.Part:
				if n.geo != null and not n.geo.idx.is_empty():
					canvas_parts += 1
					canvas_tris += n.geo.idx.size() / 3
			elif n is MeshInstance3D:
				var count: int = n.mesh.get_faces().size() / 3
				surfaces += n.mesh.get_surface_count()
				tris += count
				var s := n.get_active_material(0) as ShaderMaterial
				if s != null and s.next_pass != null:
					hull_draws += 1
					hull_tris += count
	note("nodes %d (%d per wizard), carried lights %d" % [nodes, nodes / 20, lights])
	note("offscreen: %d SubViewports, %d canvas parts, %d canvas triangles redrawn per frame" % [viewports, canvas_parts, canvas_tris])
	note("offscreen RGBA8 colour: %d bytes, %.2f MB (%.2f MiB)" % [bytes, bytes / 1e6, bytes / 1048576.0])
	note("3D: %d surfaces, %d triangles; plus ink hull %d surfaces, %d triangles" % [surfaces, tris, hull_draws, hull_tris])
	note("script over 120 ticks: rig %.3f ms/tick mean, %.3f median, %.3f worst; kinematics %.3f mean" % [
		mean(rig_ms), median(rig_ms), rig_ms.max(), mean(kin_ms)])
	if is_a:
		check(viewports == 40 and bytes == 10485760, "20 Rig A need 40 SubViewports and 10,485,760 bytes")
	else:
		check(viewports == 0, "20 Rig B need no SubViewport")
		note("wizard bodies alone: %d triangles" % (20 * bench.rig_b.wizard.triangle_count()))
		var image: Image = WizardMesh.shared_kit().image
		note("one cloak texture shared by all: %dx%d, %d bytes" % [image.get_width(), image.get_height(), image.get_data().size()])
	check(mean(rig_ms) + mean(kin_ms) < 1000.0 / 60.0, "20 wizards' scripts fit in a 60 Hz tick")
