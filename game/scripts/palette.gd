extends RefCounted
## The blacklight dark-fantasy palette, and the two 3D colour LUTs that read it.
##
## Same world, twice. Nothing in the room changes at the reveal - only what you
## are able to see it as. Crimson is the exception: it maps to the same output in
## both tables, because he was never part of the illusion.

const INK_0 := Color("05060a")
const INK_1 := Color("0b0e18")

const COBALT_0 := Color("0e1e40")
const COBALT_1 := Color("17346b")
const COBALT_2 := Color("2068db")
const ASH_0 := Color("6a7688")
const ASH_1 := Color("a8b4c4")

const CRIMSON_0 := Color("4a0c12")
const CRIMSON_1 := Color("7a141c")
const CRIMSON_2 := Color("b22424")

const UV_0 := Color("4a0d67")
const UV_1 := Color("8c19a8")
const MAGENTA := Color("e61ba0")

const CYAN_0 := Color("136d82")
const CYAN_1 := Color("24c4d8")
const CYAN_2 := Color("6cf4ff")

const AMBER_0 := Color("b85300")
const AMBER_1 := Color("f28c00")
const AMBER_2 := Color("ffd93b")
const AMBER_3 := Color("fff6c4")

## Reserved for the Hacker Man (M3). The crimson pair sits inside the preserved
## band, so he keeps his colour across the flip.
const HACKER_INK := Color("06070b")
const HACKER_CRIMSON_0 := Color("7a141c")
const HACKER_CRIMSON_1 := Color("c42430")
const HACKER_GREEN_0 := Color("22d65b")
const HACKER_GREEN_1 := Color("8bff9e")

const STOPS: Array[Color] = [
	INK_0, INK_1,
	COBALT_0, COBALT_1, COBALT_2, ASH_0, ASH_1,
	CRIMSON_0, CRIMSON_1, CRIMSON_2,
	UV_0, UV_1, MAGENTA,
	CYAN_0, CYAN_1, CYAN_2,
	AMBER_0, AMBER_1, AMBER_2, AMBER_3,
	HACKER_GREEN_0, HACKER_GREEN_1,
]

const LUT_N := 16           ## 16 levels per axis, so the strip is 256x16
const SNAP_TO_PALETTE := 0.78

const _CRIMSON_RAMP: Array = [
	[0.0, INK_0], [0.29, CRIMSON_0], [0.48, CRIMSON_1], [0.70, CRIMSON_2],
	[0.80, HACKER_CRIMSON_1], [1.0, Color("e8404a")],
]
const _PHOSPHOR_RAMP: Array = [
	[0.0, Color("000000")], [0.06, Color("010c06")], [0.16, Color("063418")],
	[0.30, Color("0a5c2a")], [0.44, Color("0e8038")], [0.60, Color("18b04c")],
	[0.80, Color("62ffa0")], [1.0, Color("d6ffd8")],
]
const _TERMINAL_AMBER_RAMP: Array = [
	[0.0, Color("000000")], [0.12, Color("1a0f06")], [0.40, Color("8a4b1a")],
	[0.70, Color("ff9020")], [0.88, Color("ffd000")], [1.0, Color("fff6c4")],
]


static func ramp(stops: Array, t: float) -> Color:
	for i in range(1, stops.size()):
		if t <= stops[i][0]:
			var a: float = stops[i - 1][0]
			var b: float = stops[i][0]
			return (stops[i - 1][1] as Color).lerp(stops[i][1], (t - a) / (b - a))
	return stops[stops.size() - 1][1]


## 1 for blood, 0 for everything else. Amber fails on its green and magenta on
## its blue. dither_lut.gdshader repeats this formula; keep the two in step.
static func crimson_mask(c: Color) -> float:
	var other := maxf(c.g, c.b)
	var purity := (c.r - other) / maxf(c.r, 0.001)
	var balance := absf(c.g - c.b) / maxf(c.r, 0.001)
	return smoothstep(0.55, 0.70, purity) \
		* (1.0 - smoothstep(0.16, 0.26, balance)) \
		* smoothstep(0.10, 0.18, c.r)


static func _fantasy(c: Color) -> Color:
	var sum := Vector3.ZERO
	var total := 0.0
	for s in STOPS:
		var dr := (c.r - s.r) * 1.1
		var dg := (c.g - s.g) * 1.4
		var db := c.b - s.b
		var d2 := dr * dr + dg * dg + db * db + 0.0004
		var w := 1.0 / (d2 * d2 * d2)
		sum += Vector3(s.r, s.g, s.b) * w
		total += w
	sum /= total
	return c.lerp(Color(sum.x, sum.y, sum.z), SNAP_TO_PALETTE)


static func _tech(c: Color) -> Color:
	var hi := maxf(c.r, maxf(c.g, c.b))
	var lo := minf(c.r, minf(c.g, c.b))
	var lum := c.r * 0.30 + c.g * 0.59 + c.b * 0.11
	var v := lerpf(lum, hi, 0.45)
	var sat := (hi - lo) / maxf(hi, 0.001)
	# Fire stays amber, and arcane violet turns out to be a warning light.
	var warm := smoothstep(0.25, 0.60, (c.r - c.b) / maxf(hi, 0.001)) \
		* smoothstep(0.20, 0.40, c.g / maxf(c.r, 0.001))
	var arcane := smoothstep(0.35, 0.75, sat) \
		* smoothstep(0.15, 0.55, (minf(c.r, c.b) - c.g) / maxf(hi, 0.001)) * 0.6
	return ramp(_PHOSPHOR_RAMP, v).lerp(ramp(_TERMINAL_AMBER_RAMP, v), maxf(warm, arcane))


static func _map(c: Color, tech: bool) -> Color:
	var base := _tech(c) if tech else _fantasy(c)
	return base.lerp(ramp(_CRIMSON_RAMP, c.r), crimson_mask(c))


## Strip layout: x = blue * 16 + red, y = green.
static func build_lut(tech: bool) -> Image:
	var img := Image.create_empty(LUT_N * LUT_N, LUT_N, false, Image.FORMAT_RGB8)
	var k := 1.0 / (LUT_N - 1)
	for b in LUT_N:
		for g in LUT_N:
			for r in LUT_N:
				img.set_pixel(b * LUT_N + r, g, _map(Color(r * k, g * k, b * k), tech))
	return img


## CPU mirror of the shader lookup (no dither), for tests.
static func sample_lut(img: Image, c: Color) -> Color:
	var n := LUT_N - 1
	return img.get_pixel(roundi(c.b * n) * LUT_N + roundi(c.r * n), roundi(c.g * n))
