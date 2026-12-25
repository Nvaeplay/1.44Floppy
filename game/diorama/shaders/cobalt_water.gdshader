shader_type spatial;
render_mode cull_back;
// Electric-cobalt river in flat colour bands. Everything is placed in world XZ,
// so separate basins line up and mesh UVs don't matter.
// Colour constants are linear light; the hex beside each is its sRGB value.

uniform float clock = 0.0;
uniform float reveal : hint_range(0.0, 1.0) = 0.0;
// World XZ of the two waterfall bases.
uniform vec2 splash_pos_a = vec2(-2.00, -3.81);
uniform vec2 splash_pos_b = vec2(3.65, 0.64);
// World XZ of the five bridge lanterns, set by whoever builds the bridge.
uniform vec2 lantern_pos[5];

const vec3 DEEP = vec3(0.0030, 0.0137, 0.3419); // #0A1F9E
const vec3 COBALT = vec3(0.0070, 0.0648, 0.8070); // #1448E8
const vec3 AZURE = vec3(0.0194, 0.2789, 1.0000); // #2690FF
const vec3 SPLASH = vec3(0.2016, 0.8550, 1.0000); // #7CEEFF
const vec3 AMBER = vec3(0.8879, 0.1746, 0.0052); // #F27410
const vec3 AMBER_CORE = vec3(1.0000, 0.5776, 0.0212); // #FFC828
const vec3 OBSIDIAN = vec3(0.0012, 0.0033, 0.0024); // #040B08
const vec3 MOSS = vec3(0.0030, 0.0194, 0.0097); // #0A2619
const vec3 EMERALD = vec3(0.0060, 0.0999, 0.0382); // #125937
const vec3 PHOSPHOR = vec3(0.0160, 0.4793, 0.1470); // #22B86B
const vec3 PHOSPHOR_HOT = vec3(0.1384, 1.0000, 0.4233); // #68FFAE
const vec3 DATA_CYAN = vec3(0.0176, 0.5776, 1.0000); // #24C8FF

// The river runs along +X +Z; the bridge crosses it along +X -Z.
const vec2 DOWNSTREAM = vec2(0.70710678, 0.70710678);
const vec2 ACROSS = vec2(0.70710678, -0.70710678);
// A lantern 2.8 m above the water mirrors 4.9 m toward a camera pitched 30 degrees.
const float STREAK_LENGTH = 6.0;
const float SPLASH_RADIUS = 2.2;

varying vec3 world_pos;

float hash21(vec2 p) {
	vec3 q = fract(vec3(p.x, p.y, p.x) * 0.1031);
	q += dot(q, q.yzx + 33.33);
	return fract((q.x + q.y) * q.z);
}

float noise(vec2 p) {
	vec2 cell = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	float low = mix(hash21(cell), hash21(cell + vec2(1.0, 0.0)), f.x);
	float high = mix(hash21(cell + vec2(0.0, 1.0)), hash21(cell + vec2(1.0, 1.0)), f.x);
	return mix(low, high, f.y);
}

// Rings that spread from the centre and break up as they go.
float splash(vec2 p, vec2 centre, float t) {
	float d = length(p - centre) / SPLASH_RADIUS;
	float ring = step(0.76, fract(d * 4.5 - t * 1.1));
	float broken = step(d, 0.25 + 0.85 * noise(p * 4.0 + t * 0.6));
	float churn = step(d, 0.10 + 0.12 * noise(p * 7.0 - t * 2.0));
	return max(ring * broken * step(d, 1.0), churn);
}

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 p = world_pos.xz;
	float along = dot(p, DOWNSTREAM);
	float across = dot(p, ACROSS);
	// Held at ten drawings a second, like hand-animated water.
	float t = floor(clock * 10.0) / 10.0;

	float ripple = 0.6 * noise(vec2(along * 1.6 - t * 0.9, across * 3.2))
			+ 0.4 * noise(vec2(along * 3.1 - t * 1.5, across * 6.0 + t * 0.3));
	float band_mid = step(0.40, ripple);
	float band_high = step(0.62, ripple);
	float foam = max(step(0.82, ripple), max(splash(p, splash_pos_a, t), splash(p, splash_pos_b, t)));

	vec3 water = mix(mix(DEEP, COBALT, band_mid), AZURE, band_high);
	water = mix(water, SPLASH, foam);

	// The same bands in obsidian, with packets running downstream in lanes.
	float lanes = across * 5.0;
	float lane = floor(lanes);
	float lane_seed = hash21(vec2(lane, 3.0));
	float stripe = step(abs(fract(lanes) - 0.5), max(0.11, fwidth(lanes) * 0.5));
	float packet = step(fract(along * 0.45 - t * (0.35 + 0.5 * lane_seed) + lane_seed * 7.0), 0.45);
	vec3 data = mix(mix(OBSIDIAN, MOSS, band_mid), EMERALD, band_high);
	data = mix(data, mix(PHOSPHOR, DATA_CYAN, step(0.55, lane_seed)), stripe * packet);
	data = mix(data, PHOSPHOR_HOT, foam);

	vec3 paint = mix(water, data, reveal);

	// Lantern light smears down the screen: from each lantern toward the viewer.
	vec2 right = normalize(INV_VIEW_MATRIX[0].xz);
	vec2 toward = vec2(-right.y, right.x);
	float streak = 0.0;
	float core = 0.0;
	for (int i = 0; i < 5; i++) {
		vec2 from_lantern = p - lantern_pos[i];
		float side = abs(dot(from_lantern, right));
		float reach = dot(from_lantern, toward) / STREAK_LENGTH;
		float wobble = noise(vec2(reach * 22.0 - t * 0.8, float(i) * 7.0 + t * 1.6));
		float on = step(0.02, reach) * step(reach, 1.0) * step(0.30 + 0.45 * reach, wobble);
		float width = 0.07 + 0.17 * wobble;
		streak = max(streak, on * step(side, width));
		core = max(core, on * step(side, width * 0.45));
	}
	paint = mix(paint, mix(AMBER, AMBER_CORE, core), streak);

	ALBEDO = paint * 0.6;
	EMISSION = paint * (0.45 + 0.35 * max(foam, streak) + 0.25 * reveal);
	ROUGHNESS = 1.0;
	SPECULAR = 0.0;
}
