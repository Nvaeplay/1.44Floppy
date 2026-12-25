shader_type spatial;
render_mode cull_back;
// Hand-painted stone, wood, leaf and metal for the province kits: soft light bands, a
// thin rim, and the phosphor circuit hiding underneath.

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform vec3 tint : source_color = vec3(1.0, 1.0, 1.0);
uniform float roughness_val : hint_range(0.0, 1.0) = 0.9;
uniform float metallic_val : hint_range(0.0, 1.0) = 0.0;
uniform float emission_boost : hint_range(0.0, 4.0) = 0.0;
uniform float preserve_amber : hint_range(0.0, 1.0) = 0.0;
uniform float sway_amp : hint_range(0.0, 0.25) = 0.0;
// Hex cells per metre.
uniform float circuit_scale : hint_range(0.25, 8.0) = 1.2;
// Extra light in the revealed traces. Above zero a few already smoulder at rest.
uniform float tech_boost : hint_range(0.0, 4.0) = 0.0;
// For surfaces that are light themselves: emission added at full reveal, no darkening.
uniform float reveal_surge : hint_range(0.0, 6.0) = 0.0;
uniform float reveal : hint_range(0.0, 1.0) = 0.0;
uniform float clock = 0.0;

#define CEL_LIGHT
#define RIM_STRENGTH 0.20
#include "res://province/shaders/province_common.gdshaderinc"

varying vec3 world_pos;
varying vec3 world_normal;

void vertex() {
	vec3 at = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	world_pos = at;
	world_normal = mat3(MODEL_MATRIX) * NORMAL;
	if (sway_amp > 0.0) {
		float gust = sin(clock * 1.1 + at.x * 0.35 + at.z * 0.28);
		float flutter = sin(clock * 2.7 + at.x * 1.9 - at.z * 1.6 + at.y * 1.4);
		vec3 push = vec3(gust + flutter * 0.35, flutter * 0.25, gust * 0.6 - flutter * 0.3);
		VERTEX += inverse(mat3(MODEL_MATRIX)) * (push * sway_amp);
	}
}

void fragment() {
	vec3 paint = texture(albedo_tex, UV).rgb * tint;
	// Slow washes of value keep a repeated wall from reading as a stamp.
	paint *= 0.90 + 0.20 * blotch(flatten(world_pos, world_normal) * 0.17);
	vec3 glow = paint * emission_boost;
	float rough = roughness_val;

	if (reveal_surge > 0.0) {
		float beat = 0.80 + 0.20 * sin(clock * 3.0 + world_pos.y * 1.5 + world_pos.x);
		glow += paint * reveal_surge * reveal * beat;
	} else if (reveal > 0.0 || tech_boost > 0.0) {
		vec2 p = flatten(world_pos, world_normal) * circuit_scale;
		// Seams stay about one screen pixel wide at every zoom.
		float seam = max(0.030, length(fwidth(world_pos)) * circuit_scale * 0.5);
		vec2 lines = circuit(p, seam, clock, reveal);
		float shown = lines.y * (1.0 - survives(paint, preserve_amber));

		vec3 dark = board(paint);
		vec3 traces = mix(PHOSPHOR, PHOSPHOR_HOT, lines.x) * lines.x * (1.0 + tech_boost);
		paint = mix(paint, dark, shown);
		glow = mix(glow + PHOSPHOR * lines.x * tech_boost * 0.04, dark * emission_boost + traces, shown);
		rough = mix(rough, min(rough, 0.55), shown);
	}

	ALBEDO = paint;
	EMISSION = glow;
	ROUGHNESS = rough;
	METALLIC = metallic_val;
	SPECULAR = 0.25;
	// VIEW assumes a perspective eye; an orthographic one looks straight down -Z.
	to_eye = normalize(mix(-VERTEX, vec3(0.0, 0.0, 1.0), PROJECTION_MATRIX[3][3]));
}
