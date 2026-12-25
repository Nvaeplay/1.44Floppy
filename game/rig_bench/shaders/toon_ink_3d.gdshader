shader_type spatial;
render_mode cull_back;
// Inked cloth: light falls in steps, shadows fill with cross-hatching, and each
// lamp draws a rim in its own temperature.

uniform sampler2D ink_tex : source_color, repeat_enable, filter_linear_mipmap_anisotropic;
uniform float glow : hint_range(0.0, 8.0) = 0.0;
uniform float hatch_density : hint_range(4.0, 80.0) = 34.0;
uniform float hatch_strength : hint_range(0.0, 1.0) = 0.35;
uniform float rim_strength : hint_range(0.0, 2.0) = 0.55;
uniform float rim_width : hint_range(0.05, 0.9) = 0.34;
uniform vec3 warm_rim : source_color = vec3(1.0, 0.62, 0.17);
uniform vec3 cool_rim : source_color = vec3(0.30, 0.88, 1.0);

varying vec3 cloth_pos;
varying float hatch;
varying float cross_hatch;

vec3 srgb_to_linear(vec3 c) {
	vec3 low = c / 12.92;
	vec3 high = pow((c + vec3(0.055)) / 1.055, vec3(2.4));
	return mix(low, high, step(vec3(0.04045), c));
}

// 1 on the stroke, 0 between strokes, fading out before the lines alias.
float strokes(float across) {
	float line = abs(fract(across) - 0.5) * 2.0;
	float blur = fwidth(across) * 2.0;
	return smoothstep(0.62 - blur, 0.62 + blur, line) * clamp(1.5 - blur * 1.5, 0.0, 1.0);
}

void vertex() {
	// Object space, so the hatching rides on the cloth instead of the screen.
	cloth_pos = VERTEX;
}

void fragment() {
	vec3 plain = srgb_to_linear(COLOR.rgb);
	ALBEDO = mix(plain, texture(ink_tex, UV).rgb, COLOR.a);
	EMISSION = ALBEDO * glow;
	ROUGHNESS = 1.0;
	SPECULAR = 0.0;
	hatch = strokes((cloth_pos.x + cloth_pos.y + cloth_pos.z * 0.6) * hatch_density);
	cross_hatch = strokes((cloth_pos.x - cloth_pos.y * 1.2 + cloth_pos.z * 0.6) * hatch_density);
}

void light() {
	float facing = dot(NORMAL, LIGHT);
	// Three tones with narrow, softened edges.
	float cel = 0.45 * smoothstep(-0.03, 0.03, facing) + 0.55 * smoothstep(0.42, 0.48, facing);
	float in_shade = 1.0 - smoothstep(0.10, 0.50, facing * ATTENUATION);
	float in_dark = 1.0 - smoothstep(-0.05, 0.22, facing * ATTENUATION);
	float ink = max(hatch * in_shade, cross_hatch * in_dark) * hatch_strength;
	DIFFUSE_LIGHT += cel * (1.0 - ink) * ATTENUATION * LIGHT_COLOR / PI;

	float edge = smoothstep(1.0 - rim_width, 1.0 - rim_width * 0.6, 1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0));
	float side = smoothstep(-0.15, 0.35, facing);
	float warmth = smoothstep(-0.1, 0.1, LIGHT_COLOR.r - LIGHT_COLOR.b);
	float power = max(LIGHT_COLOR.r, max(LIGHT_COLOR.g, LIGHT_COLOR.b)) / PI;
	SPECULAR_LIGHT += mix(cool_rim, warm_rim, warmth) * edge * side * rim_strength * power * ATTENUATION;
}
