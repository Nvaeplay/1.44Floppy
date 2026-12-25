shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_disabled, unshaded, shadows_disabled;
// Cobalt water that carries its own light.
//   Flat water: COLOR.rg flow direction, UV.x metres past the bank (negative inside),
//   UV.y metres downstream, UV2.x depth, UV2.y churn near a fall.
//   Falls: UV.x across the sheet, UV.y from the crest (0) to the splash (1).
//   Splash rings: UV.x round the ring, UV.y from the middle (0) outward (1).

uniform float is_waterfall : hint_range(0.0, 1.0) = 0.0;
uniform float is_splash : hint_range(0.0, 1.0) = 0.0;
// 0 is the clear cobalt river, 1 the indigo bog.
uniform float murk : hint_range(0.0, 1.0) = 0.0;
uniform float flow_speed = 1.6;
uniform float reveal : hint_range(0.0, 1.0) = 0.0;
uniform float clock = 0.0;

#include "res://province/shaders/province_common.gdshaderinc"

const vec3 DEEP = vec3(0.0030, 0.0137, 0.3419); // #0A1F9E
const vec3 COBALT = vec3(0.0070, 0.0648, 0.8070); // #1448E8
const vec3 AZURE = vec3(0.0194, 0.2789, 1.0000); // #2690FF
const vec3 CYAN = vec3(0.2016, 0.8550, 1.0000); // #7CEEFF
const vec3 FOAM = vec3(0.7454, 0.9734, 1.0000); // #E0FCFF
const vec3 AMBER_CORE = vec3(1.0000, 0.5776, 0.0212); // #FFC828
const vec3 DATA_CYAN = vec3(0.0176, 0.5776, 1.0000); // #24C8FF
const vec3 BOG_DEEP = vec3(0.0080, 0.0072, 0.0384); // #171436
const vec3 BOG_SHALLOW = vec3(0.0322, 0.0338, 0.1144); // #32335F
const vec3 BOG_SHEEN = vec3(0.1046, 0.1845, 0.3515); // #5B77A0

varying vec3 world_pos;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

// Noise carried along `flow`. Two copies drift and restart in turn, each unseen while it
// jumps back, so bends never stretch the pattern.
float carried(vec2 p, vec2 flow, float time) {
	float a = fract(time * 0.22);
	float b = fract(a + 0.5);
	return mix(blotches(p - flow * a), blotches(p - flow * b + 31.7), abs(2.0 * a - 1.0));
}

vec4 flat_water(vec2 flow, float along, float depth, float churn) {
	float n = carried(world_pos.xz * 0.30, flow * 1.3, clock);
	float small = carried(world_pos.xz * 0.95 + 9.0, flow * 2.8, clock);

	// Pale lines curl where the noise crosses its middle.
	float line = smoothstep(0.90, 0.985, 1.0 - abs(2.0 * n - 1.0)) * smoothstep(0.35, 0.60, small);
	float ripple = 0.5 + 0.5 * sin(along * 1.5 - clock * flow_speed * 1.5 + n * 9.0);
	float crest = smoothstep(0.80, 0.97, ripple) * smoothstep(0.45, 0.70, small);

	float body = clamp(depth / 2.3, 0.0, 1.0);
	float tone = clamp(1.0 - body + (n - 0.5) * 0.75 + ripple * 0.10, 0.0, 1.0);
	vec3 river = mix(DEEP, COBALT, smoothstep(0.02, 0.42, tone));
	river = mix(river, AZURE, smoothstep(0.45, 0.85, tone));
	vec3 bog = mix(BOG_DEEP, BOG_SHALLOW, smoothstep(0.35, 0.95, n + 0.25 * ripple));
	vec3 water = mix(river, bog, murk);
	water = mix(water, mix(CYAN, BOG_SHEEN, murk), max(line * 0.75, crest * 0.40) * mix(1.0, 0.55, murk));

	// Foam laps at the bank and boils under the falls.
	float lap = 0.22 + 0.10 * sin(clock * 1.3 + world_pos.x * 0.4 + world_pos.z * 0.3);
	float shore = 1.0 - smoothstep(lap * 0.5, lap + 0.28, depth + (small - 0.5) * 0.35);
	float foam = max(shore * mix(1.0, 0.25, murk), smoothstep(0.55, 0.95, churn * (0.55 + small)));
	water = mix(water, mix(FOAM, BOG_SHEEN, murk), foam);

	// Lantern light broken up by the ripples.
	float ember = smoothstep(0.70, 0.90, blotch(world_pos.xz * 0.085 + 5.0)) * crest;
	water += AMBER_CORE * ember * 0.30 * (1.0 - foam);

	float stream = smoothstep(0.86, 0.98, 1.0 - abs(2.0 * n - 1.0));
	float packet = smoothstep(0.55, 0.95, fract(along / 11.0 - clock * 0.45 + floor(n * 6.0) * 0.37));
	vec3 data = mix(OBSIDIAN, MOSS, tone) + PHOSPHOR * stream * (0.35 + packet);
	data = mix(data, PHOSPHOR_HOT, max(stream * packet, foam * 0.75));
	data = mix(data, DATA_CYAN, crest * 0.45);
	data += AMBER_CORE * ember * 0.30;

	float alpha = mix(mix(0.62, 0.94, body), 0.72, murk);
	return vec4(mix(water, data, reveal), max(alpha, foam * 0.95));
}

vec4 falling_sheet(vec2 uv) {
	// Stretched strands pick up speed on the way down.
	float drop = pow(uv.y, 0.75);
	float broad = blotch(vec2(uv.x * 7.0, drop * 2.0 - clock * 1.5));
	float strand = blotch(vec2(uv.x * 26.0, drop * 3.4 - clock * 2.7 + broad));
	float flow = 0.45 * broad + 0.55 * strand;
	float froth = max(1.0 - smoothstep(0.0, 0.16, uv.y), smoothstep(0.66, 1.0, uv.y));

	vec3 water = mix(COBALT, AZURE, smoothstep(0.18, 0.42, flow));
	water = mix(water, CYAN, smoothstep(0.38, 0.62, flow + froth * 0.25));
	float white = smoothstep(0.60, 0.80, flow + froth * 0.38);
	water = mix(water, FOAM, white);
	vec3 data = mix(MOSS, PHOSPHOR, smoothstep(0.30, 0.55, flow));
	data = mix(data, DATA_CYAN, smoothstep(0.55, 0.70, broad) * 0.6);
	data = mix(data, PHOSPHOR_HOT, white);

	// Torn sides. The brightest strands go over 1.0 to catch the glow.
	float side = min(uv.x, 1.0 - uv.x);
	float alpha = smoothstep(0.0, 0.09, side - 0.05 * strand) * (0.80 + 0.20 * max(white, froth));
	return vec4(mix(water, data, reveal) * (1.0 + 0.35 * white), alpha);
}

vec4 splash(float out_from) {
	float wave = fract(out_from * 2.4 - clock * 0.55);
	float torn = blotches(world_pos.xz * 1.1 - clock * 0.25);
	float ring = smoothstep(0.45, 0.85, wave) * (1.0 - smoothstep(0.90, 1.0, wave));
	float boil = 1.0 - smoothstep(0.10, 0.55, out_from);
	float foam = smoothstep(0.42, 0.70, max(ring * 0.9, boil) * (0.45 + torn));
	vec3 tone = mix(mix(CYAN, FOAM, torn), mix(PHOSPHOR, PHOSPHOR_HOT, torn), reveal);
	return vec4(tone * (1.0 + 0.25 * boil), foam * (1.0 - smoothstep(0.65, 1.0, out_from)));
}

void fragment() {
	vec4 water;
	if (is_splash > 0.5) {
		water = splash(UV.y);
	} else if (is_waterfall > 0.5) {
		water = falling_sheet(UV);
	} else {
		water = flat_water((COLOR.rg * 2.0 - 1.0) * flow_speed, UV.y, UV2.x, UV2.y);
	}
	ALBEDO = water.rgb;
	ALPHA = water.a;
}
