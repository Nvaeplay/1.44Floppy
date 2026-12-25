shader_type canvas_item;
// Final pass over the finished 320x180 world. Runs on the SubViewportContainer,
// so it executes at window resolution: everything below first snaps back to the
// virtual pixel it belongs to.
//
//   1. 8x8 Bayer ordered dither, indexed by WORLD pixel (screen pixel + camera
//      offset), so the stipple is painted on the stone and never swims.
//   2. Quantise to 16 levels per channel, which is exactly the LUT grid. The
//      lookup is therefore a texelFetch and needs no filtering.
//   3. Crossfade two LUTs. Crimson skips the fade: he looks the same either way.

uniform sampler2D lut_fantasy : filter_nearest, repeat_disable;
uniform sampler2D lut_tech : filter_nearest, repeat_disable;
uniform vec2 virtual_size = vec2(320.0, 180.0);
uniform vec2 camera_offset = vec2(0.0, 0.0);
uniform float reveal : hint_range(0.0, 1.0) = 0.0;
uniform float dither_strength : hint_range(0.0, 1.0) = 1.0;

const int BAYER[64] = {
	0, 32, 8, 40, 2, 34, 10, 42,
	48, 16, 56, 24, 50, 18, 58, 26,
	12, 44, 4, 36, 14, 46, 6, 38,
	60, 28, 52, 20, 62, 30, 54, 22,
	3, 35, 11, 43, 1, 33, 9, 41,
	51, 19, 59, 27, 49, 17, 57, 25,
	15, 47, 7, 39, 13, 45, 5, 37,
	63, 31, 55, 23, 61, 29, 53, 21
};

// Same formula as palette.gd crimson_mask().
float crimson_mask(vec3 c) {
	float other = max(c.g, c.b);
	float purity = (c.r - other) / max(c.r, 0.001);
	float balance = abs(c.g - c.b) / max(c.r, 0.001);
	return smoothstep(0.55, 0.70, purity)
			* (1.0 - smoothstep(0.16, 0.26, balance))
			* smoothstep(0.10, 0.18, c.r);
}

void fragment() {
	// UV can land on exactly 1.0, which is one pixel past the edge.
	vec2 pixel = min(floor(UV * virtual_size), virtual_size - vec2(1.0));
	vec3 src = clamp(textureLod(TEXTURE, (pixel + 0.5) / virtual_size, 0.0).rgb, 0.0, 1.0);

	ivec2 world = ivec2(pixel) + ivec2(floor(camera_offset + 0.5));
	int cell = (world.y & 7) * 8 + (world.x & 7);
	float threshold = (float(BAYER[cell]) + 0.5) / 64.0;
	threshold = mix(0.5, threshold, dither_strength);

	ivec3 q = ivec3(clamp(floor(src * 15.0 + threshold), 0.0, 15.0));
	ivec2 at = ivec2(q.b * 16 + q.r, q.g);
	vec3 fantasy = texelFetch(lut_fantasy, at, 0).rgb;
	vec3 tech = texelFetch(lut_tech, at, 0).rgb;

	float keep = crimson_mask(vec3(q) / 15.0);
	COLOR = vec4(mix(fantasy, tech, reveal * (1.0 - keep)), 1.0);
}
