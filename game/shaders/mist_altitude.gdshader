shader_type canvas_item;
render_mode unshaded, blend_mix;
// Floor-hugging mist. Each quad is a thin upright curtain: its bottom edge is
// on the ground and its top edge is quad_height pixels up. The room stacks one
// per tile row inside the Y-sort, so a figure wades through it - the curtain in
// front covers the ankles, the one behind does not.

uniform sampler2D noise_tex : repeat_enable, filter_nearest;
uniform vec3 mist_color : source_color = vec3(0.29, 0.05, 0.40);
uniform float density : hint_range(0.0, 1.0) = 0.5;
uniform float falloff : hint_range(0.25, 6.0) = 1.8;
uniform float quad_height = 16.0;
uniform vec2 drift = vec2(5.0, 1.5);
uniform float clock = 0.0;

varying vec2 world_pos;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 0.0, 1.0)).xy;
}

void fragment() {
	vec2 wp = floor(world_pos);
	// 0 at the floor, 1 at the top of the curtain, stepped to whole pixels.
	float altitude = floor((1.0 - UV.y) * quad_height) / quad_height;
	vec2 size = vec2(textureSize(noise_tex, 0));
	float a = texture(noise_tex, (wp + floor(drift * clock)) / size).r;
	float b = texture(noise_tex, (wp * vec2(0.5, 1.0) - floor(drift.yx * clock * 1.7)) / size).r;
	float body = smoothstep(0.35, 0.80, a * 0.6 + b * 0.4);
	float hug = pow(clamp(1.0 - altitude, 0.0, 1.0), falloff);
	COLOR = vec4(mist_color, body * hug * density);
}
