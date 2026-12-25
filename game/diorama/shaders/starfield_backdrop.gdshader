shader_type sky;
// Midnight void with a few pixel stars; a faint terminal grid on reveal.
// Stars are placed by screen pixel. An orthographic camera gives EYEDIR a spread
// that changes with zoom, and stars at infinity don't shift when it pans anyway.
// Colour constants are linear light; the hex beside each is its sRGB value.

// Seconds, for the twinkle. Global because writing any uniform of a sky's own
// material makes the engine bake its radiance map again; a global leaves it alone.
global uniform float sky_clock;
uniform float reveal : hint_range(0.0, 1.0) = 0.0;

const vec3 VOID_TOP = vec3(0.0027, 0.0015, 0.0091); // #090518
const vec3 VOID_LOW = vec3(0.0060, 0.0030, 0.0273); // #120A2E
const vec3 TERMINAL = vec3(0.0009, 0.0030, 0.0021); // #030A07
const vec3 GRID = vec3(0.0030, 0.0194, 0.0097); // #0A2619
const vec3 STAR_VIOLET = vec3(0.6240, 0.5520, 1.0000); // #CFC4FF
const vec3 STAR_CYAN = vec3(0.5210, 0.8070, 1.0000); // #BFE8FF
const vec3 PHOSPHOR = vec3(0.0160, 0.4793, 0.1470); // #22B86B

const float STAR_CELL = 14.0;
const float GRID_CELL = 30.0;

float hash21(vec2 p) {
	vec3 q = fract(vec3(p.x, p.y, p.x) * 0.1031);
	q += dot(q, q.yzx + 33.33);
	return fract((q.x + q.y) * q.z);
}

void sky() {
	float height = 1.0 - SCREEN_UV.y;
	if (AT_CUBEMAP_PASS) {
		height = EYEDIR.y * 0.5 + 0.5;
	}
	vec3 color = mix(mix(VOID_LOW, VOID_TOP, smoothstep(0.0, 1.0, height)), TERMINAL, reveal);

	// Ambient light only needs the gradient.
	if (!AT_CUBEMAP_PASS) {
		vec2 pixel = floor(FRAGCOORD.xy);

		vec2 cell = floor(pixel / STAR_CELL);
		vec2 inside = pixel - cell * STAR_CELL;
		// At most one star per cell, kept off the border so its arms fit.
		vec2 spot = 1.0 + floor(vec2(hash21(cell + 5.0), hash21(cell + 23.0)) * (STAR_CELL - 2.0));
		vec2 off = abs(inside - spot);
		float far = off.x + off.y;
		float seed = hash21(cell + 71.0);
		float big = step(0.985, seed);
		float shape = step(far, 0.5) + big * 0.25 * step(0.5, far) * step(far, 1.5);

		float mood = hash21(cell + 113.0);
		// Four brightness steps, so twinkling looks like swapped palette entries.
		float twinkle = floor((0.5 + 0.5 * sin(sky_clock * (0.6 + 1.8 * mood) + mood * 40.0)) * 3.99) / 3.0;
		float bright = mix(0.10, 0.55, mood * mood) * mix(0.45, 1.0, twinkle) + big * 0.35;
		vec3 star = mix(STAR_VIOLET, STAR_CYAN, step(0.6, fract(mood * 7.0)));
		star = mix(star, PHOSPHOR, reveal);
		color += star * shape * step(0.84, seed) * bright * (1.0 - 0.7 * reveal);

		vec2 rule = step(mod(pixel, GRID_CELL), vec2(0.5));
		color += GRID * (0.22 * max(rule.x, rule.y) + 0.6 * rule.x * rule.y) * reveal;
	}

	COLOR = color;
}
