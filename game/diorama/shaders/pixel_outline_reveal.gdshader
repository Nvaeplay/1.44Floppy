shader_type spatial;
render_mode unshaded, depth_test_disabled, depth_draw_never, cull_disabled;
// Full-screen quad on the camera: one-pixel ink lines, and scanlines on reveal.
// Wide things carry the line on their own rim. Things up to three pixels wide, like
// the staff, get it on the pixels around them instead, or they would be all line.
// It blends only the ink over the frame. Repainting the frame from screen_tex
// would erase see-through sparkles, which are drawn after that copy is taken.

uniform float reveal : hint_range(0.0, 1.0) = 0.0;
uniform vec3 outline_color : source_color = vec3(0.071, 0.031, 0.149); // #120826
// Depth jump that earns a line, as a fraction of the visible height. The default
// is about four pixels' worth at 270 rows, whatever the zoom.
uniform float depth_threshold : hint_range(0.001, 0.5) = 0.015;
// 1 - cos(angle) between neighbouring faces; 0.32 is about 47 degrees.
uniform float normal_threshold : hint_range(0.05, 1.0) = 0.32;

uniform sampler2D screen_tex : hint_screen_texture, filter_nearest, repeat_disable;
uniform sampler2D depth_tex : hint_depth_texture, filter_nearest, repeat_disable;
uniform sampler2D normal_tex : hint_normal_roughness_texture, filter_nearest, repeat_disable;

const vec3 REVEAL_INK = vec3(0.0006, 0.0070, 0.0030); // #02140A, linear
// Inner creases are lighter than silhouettes, so masonry doesn't turn to wire.
const float CREASE_INK = 0.7;
// Widest thing, in pixels, that is outlined from outside.
const int THIN = 3;

// View-space position of a pixel. Depth is reversed (1 near, 0 far) and already
// in Vulkan's 0..1 clip range. The divide by w is 1 for an orthographic camera
// and the real unprojection for a perspective one.
vec3 view_position(vec2 uv, mat4 inv_projection) {
	vec4 v = inv_projection * vec4(uv * 2.0 - 1.0, textureLod(depth_tex, uv, 0.0).r, 1.0);
	return v.xyz / v.w;
}

// How far a pixel stands toward the camera; the empty sky is at the far plane.
float view_z(vec2 uv, mat4 inv_projection) {
	return view_position(uv, inv_projection).z;
}

vec3 view_normal(vec2 uv) {
	return normalize(textureLod(normal_tex, uv, 0.0).xyz * 2.0 - 1.0);
}

// 1 where two touching faces fold away from the viewer. Concave folds stay clean.
float crease(vec3 here, vec3 there, vec3 normal_here, vec3 normal_there) {
	float bend = step(normal_threshold, 1.0 - dot(normal_here, normal_there));
	return bend * step(0.0, dot(normal_there - normal_here, there - here));
}

void vertex() {
	// Straight to clip space; z = 1 is the near plane.
	POSITION = vec4(VERTEX.xy, 1.0, 1.0);
}

void fragment() {
	vec2 px = vec2(1.0 / VIEWPORT_SIZE.x, 0.0);
	vec2 py = vec2(0.0, 1.0 / VIEWPORT_SIZE.y);
	vec3 here = view_position(SCREEN_UV, INV_PROJECTION_MATRIX);
	vec3 left = view_position(SCREEN_UV - px, INV_PROJECTION_MATRIX);
	vec3 right = view_position(SCREEN_UV + px, INV_PROJECTION_MATRIX);
	vec3 above = view_position(SCREEN_UV - py, INV_PROJECTION_MATRIX);
	vec3 below = view_position(SCREEN_UV + py, INV_PROJECTION_MATRIX);

	// linear_depth is metres in front of the camera. [3][3] is 1 for an
	// orthographic projection and 0 for perspective, where height grows with depth.
	float linear_depth = -here.z;
	float visible_height = 2.0 * mix(linear_depth, 1.0, PROJECTION_MATRIX[3][3]) / abs(PROJECTION_MATRIX[1][1]);
	float limit = depth_threshold * visible_height;

	// Walk out from this pixel each way, along the row and up the column, looking for
	// a drop from one pixel to the next. A sloping floor falls away too, but gently.
	float wide_x = 0.0;
	float wide_y = 0.0;
	float outer = 0.0;
	for (int side = -1; side <= 1; side += 2) {
		vec2 dx = px * float(side);
		vec2 dy = py * float(side);
		float next_x = view_z(SCREEN_UV + dx, INV_PROJECTION_MATRIX);
		float next_y = view_z(SCREEN_UV + dy, INV_PROJECTION_MATRIX);
		float run_x = here.z - next_x > limit ? 1.0 : 9.0;
		float run_y = here.z - next_y > limit ? 1.0 : 9.0;
		float ends_x = 0.0;
		float ends_y = 0.0;
		float last_x = next_x;
		float last_y = next_y;
		for (int k = 2; k <= THIN + 1; k++) {
			float far_x = view_z(SCREEN_UV + dx * float(k), INV_PROJECTION_MATRIX);
			float far_y = view_z(SCREEN_UV + dy * float(k), INV_PROJECTION_MATRIX);
			run_x = min(run_x, last_x - far_x > limit ? float(k) : 9.0);
			run_y = min(run_y, last_y - far_y > limit ? float(k) : 9.0);
			ends_x = max(ends_x, step(limit, last_x - far_x));
			ends_y = max(ends_y, step(limit, last_y - far_y));
			last_x = far_x;
			last_y = far_y;
		}
		wide_x += run_x;
		wide_y += run_y;
		// The neighbour is nearer and thin, so this pixel carries its outline.
		outer = max(outer, step(limit, next_x - here.z) * ends_x);
		outer = max(outer, step(limit, next_y - here.z) * ends_y);
	}
	bool thin_x = wide_x <= float(THIN) + 1.5;
	bool thin_y = wide_y <= float(THIN) + 1.5;

	// Nothing was drawn here: leave the stars alone, beyond any thin thing's outline.
	if (outer < 0.5 && textureLod(depth_tex, SCREEN_UV, 0.0).r <= 0.000001) {
		discard;
	}

	// Second difference: zero on any flat slope, positive only on the near side
	// of a gap. That keeps tilted floors clean and lines one pixel wide.
	float gap_x = 2.0 * here.z - left.z - right.z;
	float gap_y = 2.0 * here.z - above.z - below.z;
	bool rim_x = gap_x >= limit && !thin_x;
	bool rim_y = gap_y >= limit && !thin_y;
	// A leaning shaft steps sideways a pixel at a time. Those steps are not its ends.
	if (rim_y && thin_x) {
		vec2 off = above.z < below.z ? -py : py;
		rim_y = here.z - max(view_z(SCREEN_UV + off - px, INV_PROJECTION_MATRIX),
				view_z(SCREEN_UV + off + px, INV_PROJECTION_MATRIX)) > limit;
	}
	if (rim_x && thin_y) {
		vec2 off = left.z < right.z ? -px : px;
		rim_x = here.z - max(view_z(SCREEN_UV + off - py, INV_PROJECTION_MATRIX),
				view_z(SCREEN_UV + off + py, INV_PROJECTION_MATRIX)) > limit;
	}
	float ink = max(outer, rim_x || rim_y ? 1.0 : 0.0);

	// Only look right and down, so a crease is drawn on one of its two pixels.
	if (ink < 0.5 && !thin_x && !thin_y) {
		vec3 normal_here = view_normal(SCREEN_UV);
		float fold = 0.0;
		if (abs(gap_x) < limit) {
			fold = crease(here, right, normal_here, view_normal(SCREEN_UV + px));
		}
		if (abs(gap_y) < limit) {
			fold = max(fold, crease(here, below, normal_here, view_normal(SCREEN_UV + py)));
		}
		ink = fold * CREASE_INK;
	}

	// Every third row dims on reveal, but only where there is light to dim.
	float luma = dot(textureLod(screen_tex, SCREEN_UV, 0.0).rgb, vec3(0.2126, 0.7152, 0.0722));
	float scanline = step(mod(floor(FRAGCOORD.y), 3.0), 0.5) * smoothstep(0.0, 0.15, luma) * 0.22 * reveal;

	ALBEDO = mix(outline_color, REVEAL_INK, reveal);
	ALPHA = max(ink, scanline);
}
