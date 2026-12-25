shader_type spatial;
render_mode cull_back;
// Ice-cyan crystal: each facet takes one of four flat tones and lights itself.
// Colour constants are linear light; the hex beside each is its sRGB value.

uniform sampler2D facet_tex : source_color, filter_nearest, repeat_enable;
uniform float clock = 0.0;
uniform float reveal : hint_range(0.0, 1.0) = 0.0;
uniform float pulse_phase = 0.0;

const vec3 ICE_DEEP = vec3(0.0044, 0.1559, 0.6724); // #0E6ED6
const vec3 ICE = vec3(0.0176, 0.5776, 1.0000); // #24C8FF
const vec3 ICE_PALE = vec3(0.2623, 0.8714, 1.0000); // #8CF0FF
const vec3 WHITE = vec3(1.0, 1.0, 1.0); // #FFFFFF
const vec3 EMERALD = vec3(0.0060, 0.0999, 0.0382); // #125937
const vec3 PHOSPHOR = vec3(0.0160, 0.4793, 0.1470); // #22B86B
const vec3 PHOSPHOR_HOT = vec3(0.1384, 1.0000, 0.4233); // #68FFAE
const vec3 DATA_WHITE = vec3(0.7454, 0.9734, 1.0000); // #E0FCFF

// Upper left, toward the viewer.
const vec3 KEY = vec3(-0.40, 0.70, 0.59);

void fragment() {
	float breath = 0.5 + 0.5 * sin(clock * 1.7 + pulse_phase);

	float etched = sqrt(dot(texture(facet_tex, UV).rgb, vec3(0.2126, 0.7152, 0.0722)));
	etched = clamp((etched - 0.35) / 0.60, 0.0, 1.0);
	float key = 0.5 + 0.5 * dot(NORMAL, KEY);
	float tone = 0.55 * etched + 0.45 * key + 0.05 * breath;

	// VIEW assumes a perspective eye; an orthographic one looks straight down -Z.
	vec3 to_eye = normalize(mix(-VERTEX, vec3(0.0, 0.0, 1.0), PROJECTION_MATRIX[3][3]));
	float edge = step(0.72, 1.0 - clamp(dot(NORMAL, to_eye), 0.0, 1.0));

	float mid = step(0.34, tone);
	float pale = max(step(0.62, tone), edge);
	float spark = step(0.88, tone + edge * 0.20);

	vec3 ice = mix(mix(mix(ICE_DEEP, ICE, mid), ICE_PALE, pale), WHITE, spark);
	vec3 data = mix(mix(mix(EMERALD, PHOSPHOR, mid), PHOSPHOR_HOT, pale), DATA_WHITE, spark);
	// Some of the cyan stays in the core, so it reads as data rather than moss.
	data = mix(data, ICE, 0.35 * mid * (1.0 - pale));
	vec3 paint = mix(ice, data, reveal);

	ALBEDO = paint * 0.35;
	EMISSION = paint * (0.80 + 0.25 * breath + 0.35 * max(edge, spark));
	ROUGHNESS = 1.0;
	SPECULAR = 0.0;
}
