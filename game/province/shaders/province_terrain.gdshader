shader_type spatial;
render_mode cull_back;
// The ground. Vertex colour says what lies where: R road, G jungle, B bog, A cliff.
// Everything is laid on in world space, so chunks meet without a seam.

uniform sampler2D amethyst_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D road_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D jungle_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D bog_tex : source_color, filter_linear_mipmap, repeat_enable;
// One texel per metre, from the west edge to x = 0. White along the centreline.
uniform sampler2D west_lanes : hint_default_white, filter_linear, repeat_disable;
// Hex cells per metre.
uniform float circuit_scale : hint_range(0.1, 4.0) = 0.45;
uniform float reveal : hint_range(0.0, 1.0) = 0.0;
uniform float clock = 0.0;

#define CEL_LIGHT
#define RIM_STRENGTH 0.12
#include "res://province/shaders/province_common.gdshaderinc"

// Metres across one repeat of each texture.
const float CLIFF_SPAN = 9.0;
const float ROAD_SPAN = 5.0;
const float JUNGLE_SPAN = 7.0;
const float BOG_SPAN = 9.0;
// Open ground is grey-green moss, painted over the loam's own lights and darks.
const vec3 TURF_LOW = vec3(0.0232, 0.0284, 0.0723); // #2A2F4C
const vec3 TURF_MID = vec3(0.0437, 0.0685, 0.0844); // #3B4A52
const vec3 TURF_HIGH = vec3(0.1559, 0.2016, 0.1022); // #6E7C5A

varying vec3 world_pos;
varying vec3 world_normal;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	world_normal = mat3(MODEL_MATRIX) * NORMAL;
}

vec3 cliff(vec3 at, vec3 normal) {
	vec3 side = pow(abs(normal), vec3(5.0));
	side /= side.x + side.y + side.z;
	vec3 p = at / CLIFF_SPAN;
	return texture(amethyst_tex, p.zy).rgb * side.x + texture(amethyst_tex, p.xz).rgb * side.y
			+ texture(amethyst_tex, p.xy).rgb * side.z;
}

// Lets the painted lights of the upper layer poke through first, so edges look ragged
// by hand instead of faded.
float edge_blend(float weight, vec3 upper) {
	float height = sqrt(dot(upper, LUMA)) - 0.30;
	return smoothstep(0.34, 0.66, weight + height * 0.7 * step(0.001, weight));
}

void fragment() {
	vec3 n = normalize(world_normal);
	vec2 ground = world_pos.xz;
	float broad = blotches(ground / 26.0);
	float fine = blotches(ground / 6.5 + 40.0);

	vec3 stone = cliff(world_pos, n);
	vec3 litter = texture(jungle_tex, ground / JUNGLE_SPAN).rgb;
	float dab = sqrt(dot(litter, LUMA)) * 1.5 + (fine - 0.5) * 0.7;
	vec3 turf = mix(mix(TURF_LOW, TURF_MID, smoothstep(0.10, 0.36, dab)), TURF_HIGH, smoothstep(0.34, 0.80, dab));
	vec3 paint = mix(stone, turf, smoothstep(0.32, 0.50, broad * 0.6 + fine * 0.4) * 0.90);

	vec3 mud = texture(bog_tex, ground / BOG_SPAN).rgb;
	vec3 cobble = texture(road_tex, ground / ROAD_SPAN).rgb;
	paint = mix(paint, litter * 1.35, edge_blend(COLOR.g, litter * 2.0));
	paint = mix(paint, mud, edge_blend(COLOR.b, mud * 1.5));
	float steep = max(COLOR.a, 1.0 - smoothstep(0.66, 0.80, n.y));
	// High faces catch the sky; feet sink into indigo.
	vec3 face = stone * mix(vec3(0.62, 0.62, 0.80), vec3(1.22, 1.16, 1.18), smoothstep(-2.0, 18.0, world_pos.y));
	paint = mix(paint, face, edge_blend(steep, stone));
	float bus = edge_blend(COLOR.r, cobble) * (1.0 - smoothstep(0.75, 1.0, steep));
	float west = (1.0 - smoothstep(-12.0, 0.0, ground.x)) * (1.0 - reveal);
	float lane = texture(west_lanes, ground / vec2(320.0, 640.0) + vec2(1.0, 0.5)).r;
	float grain = blotch(ground * 1.7);
	float wear = (fine - 0.5) * 0.18 + (grain - 0.5) * 0.12 + (dab - 0.4) * 0.10;
	// The mask falls from 1 to 0 in six metres. Let islands of moss cross the verge.
	float core = smoothstep(0.43, 0.66, lane + wear);
	float road = bus * mix(1.0, core, west);
	vec3 moss = mix(litter, turf, smoothstep(0.28, 0.70, fine + wear));
	paint = mix(paint, moss, west * bus * (0.45 + 0.35 * grain));
	paint *= mix(vec3(1.0), vec3(0.74, 0.78, 0.88), west);
	cobble *= mix(vec3(1.0), vec3(0.63, 0.67, 0.76), west);
	paint = mix(paint, cobble, road);
	paint *= 0.82 + 0.36 * broad;

	vec3 glow = vec3(0.0);
	float rough = mix(0.94, 0.55, COLOR.b * (1.0 - road));
	if (reveal > 0.0) {
		float seam = max(0.030, length(fwidth(world_pos)) * circuit_scale * 0.5);
		vec2 lines = circuit(flatten(world_pos, n) * circuit_scale, seam, clock, reveal);
		float shown = lines.y * (1.0 - survives(paint, 1.0));
		// Roads were always the main bus.
		glow = mix(PHOSPHOR, PHOSPHOR_HOT, lines.x) * lines.x * (0.55 + 0.75 * bus) * shown;
		paint = mix(paint, board(paint), shown);
		rough = mix(rough, 0.60, shown);
	}

	ALBEDO = paint;
	EMISSION = glow;
	ROUGHNESS = rough;
	SPECULAR = 0.2;
	// VIEW assumes a perspective eye; an orthographic one looks straight down -Z.
	to_eye = normalize(mix(-VERTEX, vec3(0.0, 0.0, 1.0), PROJECTION_MATRIX[3][3]));
}
