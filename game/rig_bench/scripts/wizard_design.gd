extends RefCounted
## The one wizard both rigs draw: proportions, palette, embroidery and curves.
## Rig A projects these onto a plane, Rig B lofts them into a mesh, so a
## difference on screen comes from the technique and not from the design.
##
## Model space: metres, feet at y = 0, facing +Z, right hand at -X. An angle `a`
## around the body points at (sin a, 0, cos a): 0 is the front, PI the back.

const H := 1.35

const HEM_Y := 0.045 * H
const SHOULDER_Y := 0.62 * H
const COLLAR_Y := 0.655 * H
const HEM_R := 0.31 * H
const SHOULDER_R := 0.17 * H
const COLLAR_R := 0.075 * H
const FOLDS := 8
const FOLD_DEPTH := 0.12

const HEAD_Y := 0.64 * H            ## pivot the pigeon bob moves
const FACE_Y := 0.612 * H
const FACE_R := 0.082 * H
const EYE_Y := 0.592 * H
const EYE_ANGLE := 0.40

const BRIM_Y := 0.675 * H
const BRIM_R := 0.23 * H
const CROWN_R := 0.145 * H
const JOINT_Y := 0.86 * H
const JOINT_R := 0.072 * H
const TIP_DIR := Vector3(-0.45, 0.0, -0.893)    ## the crook leans back and right
const JOINT_OFFSET := 0.035
## The articulated tip, from the joint: x along TIP_DIR, y up. The first two rows
## round it off below the joint, inside the crown, so no gap opens when it leans.
const TIP_CURVE: Array[Vector2] = [
	Vector2(0.0, -0.080), Vector2(0.0, -0.050), Vector2(0.0, 0.0), Vector2(0.018, 0.070), Vector2(0.056, 0.135),
	Vector2(0.115, 0.176), Vector2(0.180, 0.150)]
const TIP_RADII: Array[float] = [0.040, 0.078, JOINT_R, 0.074, 0.050, 0.030, 0.0]

const HAND := Vector3(-0.40, 0.50 * H, 0.16)
const SLEEVE_R_PATH: Array[Vector3] = [
	Vector3(-0.13, 0.575 * H, 0.01), Vector3(-0.25, 0.545 * H, 0.07), Vector3(-0.37, 0.500 * H, 0.145)]
const SLEEVE_L_PATH: Array[Vector3] = [
	Vector3(0.13, 0.575 * H, 0.01), Vector3(0.235, 0.500 * H, 0.05), Vector3(0.300, 0.410 * H, 0.09)]
const SLEEVE_RADII: Array[float] = [0.065, 0.090, 0.120]
const HAND_R := 0.036

## Staff, measured from its foot. The grip is where the hand holds it.
const STAFF_TOP := 1.08 * H
const GRIP_Y := HAND.y
const SHAFT_TOP := 1.215
const CRYSTAL_Y := STAFF_TOP - 0.098
const CRYSTAL_HALF := 0.098
const CRYSTAL_R := 0.050

const INK := Color("05040f")
const CLOAK_SHADOW := Color("07061a")
const CLOAK_DARK := Color("101038")
const CLOAK_MID := Color("1c1b5e")
const CLOAK_LIGHT := Color("2e2480")
const GOLD := Color("e89b24")
const GOLD_LIGHT := Color("ffd058")
const LANTERN := Color("ff9e2c")
const LANTERN_CORE := Color("ffd86b")
const EYE_WARM := Color("ffd86b")
const CYAN := Color("1ca8ff")
const CYAN_LIGHT := Color("4ce0ff")
const CYAN_CORE := Color("c8f8ff")
const AMBIENT := Color("181a4a")
const AMBIENT_VIOLET := Color("3c1c8c")
const MOONLIGHT := Color("5e2ac4")
const WOOD_DARK := Color("1f1420")
const WOOD_LIGHT := Color("5a3a34")
const BOOT_DARK := Color("0d0a14")
const BOOT_LIGHT := Color("2c1f2e")

const MOON_ANGLE := PI
const MOON_Y := 0.35 * H
const MOON_TALL := 0.16 * H
## Golden starbursts: angle, height, radius, points.
const STARS: Array[Vector4] = [
	Vector4(PI - 0.62, 0.440 * H, 0.046, 8), Vector4(PI + 0.62, 0.440 * H, 0.046, 8),
	Vector4(PI - 0.42, 0.545 * H, 0.026, 4), Vector4(PI + 0.42, 0.545 * H, 0.026, 4),
	Vector4(PI - 0.78, 0.270 * H, 0.030, 4), Vector4(PI + 0.78, 0.270 * H, 0.030, 4),
	Vector4(PI, 0.160 * H, 0.044, 8), Vector4(PI - 0.45, 0.145 * H, 0.030, 4),
	Vector4(PI + 0.45, 0.145 * H, 0.030, 4), Vector4(PI - 0.90, 0.160 * H, 0.044, 8),
	Vector4(PI + 0.90, 0.160 * H, 0.044, 8), Vector4(PI - 1.35, 0.145 * H, 0.030, 4),
	Vector4(PI + 1.35, 0.145 * H, 0.030, 4), Vector4(PI - 1.30, 0.380 * H, 0.040, 8),
	Vector4(PI + 1.30, 0.380 * H, 0.040, 8), Vector4(0.45, 0.160 * H, 0.044, 8),
	Vector4(-0.45, 0.160 * H, 0.044, 8), Vector4(0.62, 0.350 * H, 0.030, 4),
	Vector4(-0.62, 0.350 * H, 0.030, 4)]


## Cloak radius at t (0 hem, 1 shoulder) and angle a. Ridges touch the nominal
## radius and valleys cut in, so the hem is never wider than HEM_R.
static func cloak_radius(t: float, a: float) -> float:
	var k := clampf(t, 0.0, 1.0)
	var bell := SHOULDER_R + (HEM_R - SHOULDER_R) * pow(1.0 - k, 1.2)
	return bell * (1.0 - FOLD_DEPTH * (1.0 - k) * (0.5 - 0.5 * cos(FOLDS * a)))


static func cloak_t(y: float) -> float:
	return (y - HEM_Y) / (SHOULDER_Y - HEM_Y)


## Wavy brim: turned up over the eyes, drooping behind. k is 0 at the crown.
static func brim_lift(a: float, k: float) -> float:
	return k * k * (0.050 * cos(a) + 0.014 * sin(3.0 * a + 0.6))


static func tip_path() -> PackedVector3Array:
	var out := PackedVector3Array()
	for p in TIP_CURVE:
		out.append(TIP_DIR * p.x + Vector3.UP * p.y)
	return out


static func joint() -> Vector3:
	return TIP_DIR * JOINT_OFFSET + Vector3.UP * JOINT_Y


## Gnarled shaft, relative to the grip.
static func shaft_path() -> PackedVector3Array:
	var out := PackedVector3Array()
	for i in 9:
		var k := i / 8.0
		out.append(Vector3(sin(k * 9.0) * 0.014, k * SHAFT_TOP - GRIP_Y, cos(k * 7.0 + 0.8) * 0.012))
	return out


static func shaft_radii() -> Array[float]:
	var out: Array[float] = []
	for i in 9:
		out.append(0.021 + 0.005 * sin(i * 2.3) + 0.006 * (i / 8.0))
	return out


## Three crooked prongs cradling the crystal, relative to the grip.
static func prong_path(i: int) -> PackedVector3Array:
	var a := i * TAU / 3.0 + 0.5
	var out_dir := Vector3(sin(a), 0.0, cos(a))
	var base := Vector3.UP * (SHAFT_TOP - 0.03 - GRIP_Y)
	return PackedVector3Array([base, base + out_dir * 0.062 + Vector3.UP * 0.060,
		base + out_dir * 0.066 + Vector3.UP * (0.125 + 0.012 * i),
		base + out_dir * 0.036 + Vector3.UP * (0.178 + 0.014 * i)])


const PRONG_RADII: Array[float] = [0.020, 0.015, 0.011, 0.0]


## Rim of a starburst; it is star-shaped about its centre, so fans fill it.
## The 8-point star alternates long and short rays.
static func star_rim(radius: float, points: int) -> PackedVector2Array:
	var out := PackedVector2Array()
	for i in points * 2:
		var r := radius * (0.26 if points == 8 else 0.20)
		if i % 2 == 0:
			r = radius * (0.62 if points == 8 and i % 4 == 2 else 1.0)
		var a := i * PI / points
		out.append(Vector2(sin(a), cos(a)) * r)
	return out


## Crescent as matching outer and inner arcs, tip to tip.
static func moon_arcs(tall: float, n := 14) -> Array[PackedVector2Array]:
	var big := tall * 0.5
	var bite := big * 0.80
	var shift := big * 0.42
	var x := (shift * shift + big * big - bite * bite) / (2.0 * shift)
	var y := sqrt(big * big - x * x)
	var a0 := atan2(y, x)
	var b0 := atan2(y, x - shift)
	var outer := PackedVector2Array()
	var inner := PackedVector2Array()
	for i in n + 1:
		var k := float(i) / n
		outer.append(Vector2.from_angle(lerpf(a0, TAU - a0, k)) * big)
		inner.append(Vector2.from_angle(lerpf(b0, TAU - b0, k)) * bite + Vector2(shift, 0.0))
	return [outer, inner]


# ------------------------------------------------- props both rigs carry alike

static func _soft_disc(centre: Color, edge: Color) -> GradientTexture2D:
	var g := Gradient.new()
	g.set_color(0, centre)
	g.set_color(1, edge)
	var t := GradientTexture2D.new()
	t.gradient = g
	t.width = 64
	t.height = 64
	t.fill = GradientTexture2D.FILL_RADIAL
	t.fill_from = Vector2(0.5, 0.5)
	t.fill_to = Vector2(1.0, 0.5)
	return t


static func make_contact_shadow() -> MeshInstance3D:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.albedo_texture = _soft_disc(Color(0.01, 0.005, 0.04, 0.72), Color(0.01, 0.005, 0.04, 0.0))
	var mesh := PlaneMesh.new()
	mesh.size = Vector2(1.08, 1.08)
	mesh.material = m
	var node := MeshInstance3D.new()
	node.name = "ContactShadow"
	node.mesh = mesh
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return node


static func make_crystal_light() -> OmniLight3D:
	var light := OmniLight3D.new()
	light.name = "CrystalLight"
	light.light_color = CYAN_LIGHT
	light.light_energy = 1.6
	light.omni_range = 2.8
	light.omni_attenuation = 1.3
	return light


static func make_crystal_aura() -> MeshInstance3D:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	m.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	m.albedo_texture = _soft_disc(Color(CYAN_LIGHT, 0.55), Color(CYAN, 0.0))
	var mesh := QuadMesh.new()
	mesh.size = Vector2(0.52, 0.52)
	mesh.material = m
	var node := MeshInstance3D.new()
	node.name = "CrystalAura"
	node.mesh = mesh
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return node


## Lays the contact shadow on the ground, tilted with the slope.
static func ground_transform(ground: Vector3, normal: Vector3) -> Transform3D:
	var side := normal.cross(Vector3.BACK).normalized()
	return Transform3D(Basis(side, normal, side.cross(normal)), ground + normal * 0.004)
