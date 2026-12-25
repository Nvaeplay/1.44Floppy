shader_type spatial;
render_mode cull_back;
// Pixel-art stone, bark, leaf and cloth: three light bands, a warm or cold rim,
// and the phosphor circuit hiding underneath.
// Colour constants are linear light; the hex beside each is its sRGB value.

uniform sampler2D albedo_tex : source_color, filter_nearest, repeat_enable;
uniform vec3 tint : source_color = vec3(1.0, 1.0, 1.0);
uniform float reveal : hint_range(0.0, 1.0) = 0.0;
uniform float emission_boost : hint_range(0.0, 4.0) = 0.0;
// Hex cells per metre.
uniform float circuit_scale : hint_range(0.5, 8.0) = 2.0;
uniform float preserve_amber : hint_range(0.0, 1.0) = 1.0;
uniform float sway_amp : hint_range(0.0, 0.25) = 0.0;
uniform float clock = 0.0;

const vec3 OBSIDIAN = vec3(0.0012, 0.0033, 0.0024); // #040B08
const vec3 MOSS = vec3(0.0030, 0.0194, 0.0097); // #0A2619
const vec3 EMERALD = vec3(0.0060, 0.0999, 0.0382); // #125937
const vec3 PHOSPHOR = vec3(0.0160, 0.4793, 0.1470); // #22B86B
const vec3 PHOSPHOR_HOT = vec3(0.1384, 1.0000, 0.4233); // #68FFAE
const vec3 WARM_RIM = vec3(1.0000, 0.5776, 0.0212); // #FFC828
const vec3 COOL_RIM = vec3(0.2016, 0.8550, 1.0000); // #7CEEFF

const vec2 HEX = vec2(1.0, 1.7320508);

varying vec3 world_pos;
varying vec3 world_normal;
varying float rim;

float hash21(vec2 p) {
	vec3 q = fract(vec3(p.x, p.y, p.x) * 0.1031);
	q += dot(q, q.yzx + 33.33);
	return fract((q.x + q.y) * q.z);
}

// How much of a colour survives the reveal: amber by choice, pure crimson always.
// Plum bark is red-leaning too, but its saturation stays below the crimson gate.
float survives(vec3 linear_color) {
	vec3 c = sqrt(max(linear_color, vec3(0.0)));
	float top = max(max(c.r, max(c.g, c.b)), 0.001);
	float red_led = step(max(c.g, c.b) * 0.97, c.r);
	float amber = red_led * smoothstep(0.10, 0.22, (c.g - c.b) / top);
	float crimson = red_led * (1.0 - amber) * smoothstep(0.52, 0.64, (c.r - max(c.g, c.b)) / top);
	return max(amber * preserve_amber, crimson);
}

void vertex() {
	vec3 at = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	world_pos = at;
	world_normal = mat3(MODEL_MATRIX) * NORMAL;
	if (sway_amp > 0.0) {
		float gust = sin(clock * 1.3 + at.x * 0.9 + at.z * 0.7);
		float flutter = sin(clock * 3.1 + at.x * 2.7 - at.z * 2.1 + at.y * 1.9);
		vec3 push = vec3(gust + flutter * 0.35, flutter * 0.25, gust * 0.6 - flutter * 0.3);
		VERTEX += inverse(mat3(MODEL_MATRIX)) * (push * sway_amp);
	}
}

void fragment() {
	vec3 paint = texture(albedo_tex, UV).rgb * tint;
	vec3 glow = paint * emission_boost;

	if (reveal > 0.0) {
		// Flatten onto the axis this face looks along most.
		vec3 facing = abs(world_normal);
		vec2 plane = world_pos.xy;
		if (facing.y >= max(facing.x, facing.z)) {
			plane = world_pos.xz;
		} else if (facing.x > facing.z) {
			plane = world_pos.zy;
		}
		vec2 p = plane * circuit_scale;
		// Seams stay at least about one screen pixel wide at every zoom.
		float seam = max(0.035, length(fwidth(world_pos)) * circuit_scale * 0.4);

		vec2 a = mod(p, HEX) - HEX * 0.5;
		vec2 b = mod(p - HEX * 0.5, HEX) - HEX * 0.5;
		vec2 local = dot(a, a) < dot(b, b) ? a : b;
		vec2 id = floor((p - local) * 2.0 + 0.5);
		vec2 q = abs(local);
		float to_edge = 0.5 - max(q.x, dot(q, HEX * 0.5));
		float seed = hash21(id);

		// Etched cell borders with gaps, plus a wire and solder pad in some cells.
		float border = step(to_edge, seam) * step(0.30, seed);
		float wire = step(q.y, seam) * step(0.0, local.x);
		float pad = step(length(local), 0.10 + seam);
		float trace = max(border, max(wire, pad) * step(0.62, seed));
		float pulse = step(0.80, fract(seed + (id.x + id.y) * 0.04 - clock * 0.35));

		// Cells wake one after another, all of them by reveal = 1.
		float wake = hash21(id + 17.0) * 0.5;
		float shown = smoothstep(wake, wake + 0.5, reveal) * (1.0 - survives(paint));

		float tone = clamp((sqrt(dot(paint, vec3(0.2126, 0.7152, 0.0722))) - 0.10) / 0.45, 0.0, 1.0);
		vec3 dark = mix(OBSIDIAN, MOSS, clamp(tone * 2.0, 0.0, 1.0));
		dark = mix(dark, EMERALD, clamp(tone * 2.0 - 1.0, 0.0, 1.0));
		vec3 lit_trace = mix(PHOSPHOR * 0.55, PHOSPHOR_HOT, pulse) * trace;

		paint = mix(paint, dark, shown);
		glow = mix(glow, dark * emission_boost + lit_trace, shown);
	}

	ALBEDO = paint;
	EMISSION = glow;
	ROUGHNESS = 1.0;
	SPECULAR = 0.0;

	// VIEW assumes a perspective eye; an orthographic one looks straight down -Z.
	vec3 to_eye = normalize(mix(-VERTEX, vec3(0.0, 0.0, 1.0), PROJECTION_MATRIX[3][3]));
	rim = step(0.70, 1.0 - clamp(dot(NORMAL, to_eye), 0.0, 1.0));
}

void light() {
	float facing = dot(NORMAL, LIGHT);
	// Shade, half light, full light.
	float cel = 0.45 * step(0.04, facing) + 0.55 * step(0.50, facing);
	// Falloff and shadow edges step too, softened so distant pools don't ring.
	float reach = mix(ATTENUATION, floor(ATTENUATION * 6.0 + 0.5) / 6.0, 0.6);
	DIFFUSE_LIGHT += cel * reach * LIGHT_COLOR / PI;

	float warmth = smoothstep(-0.1, 0.1, LIGHT_COLOR.r - LIGHT_COLOR.b);
	vec3 cool = mix(COOL_RIM, PHOSPHOR_HOT, reveal);
	float power = max(LIGHT_COLOR.r, max(LIGHT_COLOR.g, LIGHT_COLOR.b)) / PI;
	SPECULAR_LIGHT += mix(cool, WARM_RIM, warmth) * rim * step(0.04, facing) * reach * power * 0.22;
}
