shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled, skip_vertex_transform;
// Loose code characters hanging in the world. One quad is one glyph, always square to the
// view, so it reads the same from the diorama, over the shoulder and in first person.
//
// The instance says what a glyph does; the graphics card does all the moving:
//   transform  X axis is its size, Y axis the path it drifts along, origin where it starts
//   COLOR      its colour, linear
//   CUSTOM     x glyph 0..15, y phase, z drifts per second (0 stays put)
// Neighbours in the atlas are pairs (0 and 1, { and }, / and \), and a glyph that slips
// turns into its twin.

uniform sampler2D atlas : filter_nearest, repeat_disable, hint_default_transparent;
uniform float clock = 0.0;
uniform float reveal : hint_range(0.0, 1.0) = 0.0;
// 0 is off, 1 subtle, 1.8 vibrant.
uniform float intensity : hint_range(0.0, 2.5) = 1.0;
// 1 picks a new glyph for every drift, 0 keeps the one it was given.
uniform float wander : hint_range(0.0, 1.0) = 0.0;
// 1 flies its path once and is gone, 0 starts over.
uniform float one_shot : hint_range(0.0, 1.0) = 0.0;
// How far the reveal pulls the colours over.
uniform float reveal_tint : hint_range(0.0, 1.0) = 0.75;

const vec3 PHOSPHOR = vec3(0.138, 1.0, 0.423);  // #68FFAE, linear
const vec3 CYAN = vec3(0.018, 0.578, 1.0);      // #24C8FF, linear
// Dots along one side of a glyph.
const float DOTS = 8.0;
// Share of the glyphs shown at intensity 1.
const float SUBTLE_SHARE = 0.62;
// Share of the beats a glyph spends as its twin.
const float SLIP = 0.2;
// Alpha of the soft margin in the atlas lies below this, the stroke above.
const float STROKE = 0.7;

varying vec4 tint;
varying flat int glyph;

float hash(float a, float b) {
	return fract(sin(dot(vec2(a, b), vec2(12.9898, 78.233))) * 43758.5453);
}

void vertex() {
	float seed = fract(float(INSTANCE_ID) * 0.618034 + 0.31);
	float size = length(MODEL_MATRIX[0].xyz);
	float run = clock * INSTANCE_CUSTOM.z + INSTANCE_CUSTOM.y;

	// Where it is on its path, and how much of it is there.
	bool drifts = INSTANCE_CUSTOM.z > 0.0;
	float life = drifts ? fract(run) : 0.0;
	float shown = drifts ? smoothstep(0.0, 0.18, life) * (1.0 - smoothstep(0.65, 1.0, life))
			: 0.78 + 0.22 * sin(clock * 1.3 + seed * TAU);
	if (one_shot > 0.5) {
		float t = clamp(run, 0.0, 1.0);
		life = 1.0 - (1.0 - t) * (1.0 - t);
		shown = 1.0 - smoothstep(0.55, 1.0, t);
	} else {
		float share = SUBTLE_SHARE * intensity * (1.0 + 0.3 * reveal);
		shown *= smoothstep(seed - 0.05, seed + 0.05, share);
	}
	vec3 at = MODEL_MATRIX[3].xyz + MODEL_MATRIX[1].xyz * life;
	at.xz += vec2(sin(clock * 0.7 + seed * 40.0), cos(clock * 0.6 + seed * 70.0)) * 0.03 * (1.0 - one_shot);

	// Each keeps its own beat, 2 to 4 a second, and most beats change nothing.
	float beat = floor(clock * mix(2.0, 4.0, seed) + seed * 9.0);
	glyph = clamp(int(INSTANCE_CUSTOM.x + 0.5), 0, 15);
	if (wander > 0.5) {
		glyph = int(hash(floor(run), seed) * 15.99);
	}
	if (hash(beat, seed) < SLIP) {
		glyph = glyph ^ 1;
	}

	vec4 eye = VIEW_MATRIX * vec4(at, 1.0);
	// [3][3] is 1 for an orthographic camera.
	bool level_view = PROJECTION_MATRIX[3][3] > 0.5;
	float away = level_view ? 1.0 : max(-eye.z, 0.05);
	float pixels = abs(PROJECTION_MATRIX[1][1]) * 0.5 * VIEWPORT_SIZE.y / away; // in a metre
	float side = size;
	if (level_view) {
		// Whole pixels to a dot, set on the pixel grid: as sharp as print.
		side = DOTS * max(round(size * pixels / DOTS), 1.0) / pixels;
		eye.xy = round(eye.xy * pixels) / pixels;
	} else {
		// Too far to read is only noise, and at the end of one's nose it is a wall.
		shown *= smoothstep(4.0, 7.0, size * pixels) * smoothstep(0.35, 0.9, away);
	}
	// A little toward the lens, so the quad does not cut into the bark or stone behind it.
	vec3 to_lens = level_view ? vec3(0.0, 0.0, 1.0) : -normalize(eye.xyz);
	eye.xyz += to_lens * min(size * 0.6, away * 0.3);

	if (intensity <= 0.0 || size <= 0.0 || shown <= 0.01) {
		side = 0.0;
	}
	VERTEX = eye.xyz + vec3(VERTEX.xy * side, 0.0);
	NORMAL = vec3(0.0, 0.0, 1.0);

	vec3 truth = mix(PHOSPHOR, CYAN, step(0.62, seed));
	tint.rgb = mix(COLOR.rgb, truth, reveal * reveal_tint) * intensity * (1.0 + 0.45 * reveal);
	tint.a = shown * clamp(0.55 + 0.35 * intensity, 0.0, 1.0);
}

void fragment() {
	vec2 cell = vec2(float(glyph % 4), float(glyph / 4));
	float ink = texture(atlas, (cell + clamp(UV, 0.001, 0.999)) * 0.25).a;
	float stroke = step(STROKE, ink);
	// The margin is a dim halo round the stroke. It lights up on reveal.
	float halo = mix(0.75, 1.5, reveal);
	ALBEDO = tint.rgb * mix(0.35 * halo, 1.0, stroke);
	ALPHA = clamp(ink * mix(halo, 1.0, stroke), 0.0, 1.0) * tint.a;
	if (ALPHA < 0.15) {
		discard;
	}
}
