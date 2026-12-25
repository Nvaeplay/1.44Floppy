shader_type canvas_item;
// G: a light stipple in the dark tones and a little paper grain.

uniform sampler2D screen_tex : hint_screen_texture, filter_nearest, repeat_disable;
uniform float pixel_size : hint_range(1.0, 8.0) = 2.0;
uniform float stipple : hint_range(0.0, 1.0) = 0.16;
uniform float grain : hint_range(0.0, 0.2) = 0.03;

float hash21(vec2 p) {
	vec3 q = fract(vec3(p.x, p.y, p.x) * 0.1031);
	q += dot(q, q.yzx + 33.33);
	return fract((q.x + q.y) * q.z);
}

// 4x4 ordered threshold, 0 to 15/16.
float bayer4(vec2 cell) {
	vec2 fine = mod(cell, 2.0);
	vec2 coarse = mod(floor(cell * 0.5), 2.0);
	float a = fine.x * 2.0 + fine.y * 3.0 - 4.0 * fine.x * fine.y;
	float b = coarse.x * 2.0 + coarse.y * 3.0 - 4.0 * coarse.x * coarse.y;
	return (a * 4.0 + b) / 16.0;
}

void fragment() {
	vec2 texel = SCREEN_PIXEL_SIZE * pixel_size;
	vec2 cell = floor(SCREEN_UV / texel);
	vec3 paint = textureLod(screen_tex, (cell + 0.5) * texel, 0.0).rgb;
	float luma = dot(paint, vec3(0.299, 0.587, 0.114));

	// Dots thicken as the tone darkens, and leave black and highlights alone.
	float dots = step(luma * 1.6, bayer4(cell)) * smoothstep(0.02, 0.12, luma);
	paint *= 1.0 - dots * stipple;
	paint += (hash21(cell) - 0.5) * grain;
	COLOR = vec4(clamp(paint, vec3(0.0), vec3(1.0)), 1.0);
}
