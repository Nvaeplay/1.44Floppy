shader_type spatial;
render_mode cull_disabled, unshaded;
// A falling sheet cut into pixel columns. UV.x runs across the chute and UV.y
// runs from the crest (0) to the splash (1).
// Colour constants are linear light; the hex beside each is its sRGB value.

uniform float clock = 0.0;
uniform float reveal : hint_range(0.0, 1.0) = 0.0;

const vec3 COBALT = vec3(0.0070, 0.0648, 0.8070); // #1448E8
const vec3 AZURE = vec3(0.0194, 0.2789, 1.0000); // #2690FF
const vec3 CYAN = vec3(0.2016, 0.8550, 1.0000); // #7CEEFF
const vec3 FOAM = vec3(0.7454, 0.9734, 1.0000); // #E0FCFF
const vec3 MOSS = vec3(0.0030, 0.0194, 0.0097); // #0A2619
const vec3 PHOSPHOR = vec3(0.0160, 0.4793, 0.1470); // #22B86B
const vec3 DATA_CYAN = vec3(0.0176, 0.5776, 1.0000); // #24C8FF
const vec3 PHOSPHOR_HOT = vec3(0.1384, 1.0000, 0.4233); // #68FFAE

const float COLUMNS = 28.0;
const float ROWS = 40.0;
const float CREST = 0.14;
const float BASE = 0.84;

float hash21(vec2 p) {
	vec3 q = fract(vec3(p.x, p.y, p.x) * 0.1031);
	q += dot(q, q.yzx + 33.33);
	return fract((q.x + q.y) * q.z);
}

// Smooth down the fall, hard-edged between columns.
float strand(float column, float v) {
	float row = floor(v);
	float f = fract(v);
	return mix(hash21(vec2(column, row)), hash21(vec2(column, row + 1.0)), f * f * (3.0 - 2.0 * f));
}

void fragment() {
	float column = floor(UV.x * COLUMNS);
	float row = floor(UV.y * ROWS);
	float v = (row + 0.5) / ROWS;
	float t = floor(clock * 15.0) / 15.0;
	float speed = 2.6 + 1.6 * hash21(vec2(column, 91.0));

	// Broad ribbons three columns wide, with fine strands over them.
	float flow = 0.55 * strand(floor(column / 3.0) + 40.0, v * 3.0 - t * 2.6)
			+ 0.45 * strand(column, v * 6.0 - t * speed);

	// Froth boils in place, with a ragged lower and upper lip.
	float boil = hash21(vec2(column, row + floor(clock * 8.0) * 13.0));
	float crest = step(v, CREST * (0.55 + 0.45 * boil));
	float base = step(BASE + (1.0 - BASE) * 0.45 * boil, v);
	float froth = max(crest, base);
	flow += 0.18 * max(1.0 - smoothstep(0.0, CREST * 1.6, v), smoothstep(BASE - 0.10, 1.0, v));

	float to_azure = step(0.38, flow);
	float to_cyan = step(0.60, flow);
	float to_foam = max(step(0.78, flow), froth * step(0.30, boil));
	to_cyan = max(to_cyan, froth);

	vec3 water = mix(COBALT, AZURE, to_azure);
	water = mix(water, CYAN, to_cyan);
	water = mix(water, FOAM, to_foam);

	vec3 data = mix(MOSS, PHOSPHOR, to_azure);
	data = mix(data, DATA_CYAN, to_cyan * step(0.5, hash21(vec2(column, 7.0))));
	data = mix(data, PHOSPHOR_HOT, to_foam);

	// Unshaded, so the brightest strands go a little over 1.0 to catch the glow.
	ALBEDO = mix(water, data, reveal) * (1.0 + 0.25 * to_foam + 0.15 * reveal * to_cyan);
}
