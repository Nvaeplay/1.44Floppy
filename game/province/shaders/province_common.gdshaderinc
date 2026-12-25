// Shared by the province shaders: palette, noise and the hidden hex circuit.
// Colour constants are linear light; the hex beside each is its sRGB value.

const vec3 OBSIDIAN = vec3(0.0012, 0.0033, 0.0024); // #040B08
const vec3 MOSS = vec3(0.0030, 0.0194, 0.0097); // #0A2619
const vec3 EMERALD = vec3(0.0060, 0.0999, 0.0382); // #125937
const vec3 PHOSPHOR = vec3(0.0160, 0.4793, 0.1470); // #22B86B
const vec3 PHOSPHOR_HOT = vec3(0.1384, 1.0000, 0.4233); // #68FFAE
const vec3 WARM_RIM = vec3(1.0000, 0.5776, 0.0212); // #FFC828
const vec3 COOL_RIM = vec3(0.2016, 0.8550, 1.0000); // #7CEEFF
const vec3 LUMA = vec3(0.2126, 0.7152, 0.0722);

const vec2 HEX = vec2(1.0, 1.7320508);

float hash21(vec2 p) {
	vec3 q = fract(vec3(p.x, p.y, p.x) * 0.1031);
	q += dot(q, q.yzx + 33.33);
	return fract((q.x + q.y) * q.z);
}

// Soft blotches one unit across, 0..1.
float blotch(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash21(i), hash21(i + vec2(1.0, 0.0)), f.x),
			mix(hash21(i + vec2(0.0, 1.0)), hash21(i + vec2(1.0, 1.0)), f.x), f.y);
}

float blotches(vec2 p) {
	return 0.65 * blotch(p) + 0.35 * blotch(p * 2.13 + 17.3);
}

// How much of a colour survives the reveal: amber by choice, pure crimson always.
float survives(vec3 linear_color, float keep_amber) {
	vec3 c = sqrt(max(linear_color, vec3(0.0)));
	float top = max(max(c.r, max(c.g, c.b)), 0.001);
	float red_led = step(max(c.g, c.b) * 0.97, c.r);
	float amber = red_led * smoothstep(0.10, 0.22, (c.g - c.b) / top);
	float crimson = red_led * (1.0 - amber) * smoothstep(0.52, 0.64, (c.r - max(c.g, c.b)) / top);
	return max(amber * keep_amber, crimson);
}

// Hex circuit under a flat patch of surface, in cells. x: how strongly a trace is lit,
// y: how far this cell has woken at `amount` of reveal. All are awake by 1.
vec2 circuit(vec2 p, float seam, float time, float amount) {
	vec2 a = mod(p, HEX) - HEX * 0.5;
	vec2 b = mod(p - HEX * 0.5, HEX) - HEX * 0.5;
	vec2 local = dot(a, a) < dot(b, b) ? a : b;
	vec2 id = floor((p - local) * 2.0 + 0.5);
	vec2 q = abs(local);
	float to_edge = 0.5 - max(q.x, dot(q, HEX * 0.5));
	float seed = hash21(id);

	// Etched cell borders with gaps, plus a wire and solder pad in some cells.
	float border = (1.0 - smoothstep(seam * 0.6, seam * 1.5, to_edge)) * step(0.30, seed);
	float wire = (1.0 - smoothstep(seam * 0.6, seam * 1.5, q.y)) * step(0.0, local.x);
	float pad = 1.0 - smoothstep(0.09 + seam * 0.5, 0.12 + seam, length(local));
	float trace = max(border, max(wire, pad) * step(0.62, seed));
	float beat = fract(seed + (id.x + id.y) * 0.04 - time * 0.35);
	float pulse = smoothstep(0.72, 0.86, beat) * (1.0 - smoothstep(0.92, 1.0, beat));

	float wake = hash21(id + 17.0) * 0.5;
	return vec2(trace * (0.45 + 0.55 * pulse), smoothstep(wake, wake + 0.5, amount));
}

// The dark board a painted colour turns into.
vec3 board(vec3 paint) {
	float tone = clamp((sqrt(dot(paint, LUMA)) - 0.10) / 0.45, 0.0, 1.0);
	return mix(mix(OBSIDIAN, MOSS, clamp(tone * 2.0, 0.0, 1.0)), EMERALD, clamp(tone * 2.0 - 1.0, 0.0, 1.0));
}

// Flattens a world position onto the axis its face looks along most.
vec2 flatten(vec3 at, vec3 normal) {
	vec3 facing = abs(normal);
	if (facing.y >= max(facing.x, facing.z)) {
		return at.xz;
	}
	return facing.x > facing.z ? at.zy : at.xy;
}

#ifdef CEL_LIGHT
varying vec3 to_eye;

// Shade, half light and full light with brushed edges, a stepped highlight sized by
// roughness, and a rim that is warm under warm lamps and cold under the moon.
void light() {
	float facing = dot(NORMAL, LIGHT);
	float cel = 0.42 * smoothstep(-0.04, 0.10, facing) + 0.58 * smoothstep(0.38, 0.62, facing);
	DIFFUSE_LIGHT += cel * ATTENUATION * LIGHT_COLOR / PI;

	float gloss = 1.0 - ROUGHNESS;
	float glint = pow(max(dot(NORMAL, normalize(LIGHT + to_eye)), 0.0), mix(5.0, 90.0, gloss * gloss));
	glint = 0.35 * smoothstep(0.20, 0.45, glint) + 0.65 * smoothstep(0.62, 0.86, glint);
	vec3 shine = mix(vec3(0.10 * gloss), ALBEDO * 1.6, METALLIC);

	float warmth = smoothstep(-0.1, 0.1, LIGHT_COLOR.r - LIGHT_COLOR.b);
	float rim = smoothstep(0.62, 0.86, 1.0 - clamp(dot(NORMAL, to_eye), 0.0, 1.0));
	vec3 edge = mix(mix(COOL_RIM, PHOSPHOR_HOT, reveal), WARM_RIM, warmth) * rim * RIM_STRENGTH;
	SPECULAR_LIGHT += (shine * glint + edge) * smoothstep(0.0, 0.12, facing) * ATTENUATION * LIGHT_COLOR / PI;
}
#endif
