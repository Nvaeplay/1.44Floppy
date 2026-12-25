shader_type spatial;
render_mode cull_front, unshaded, shadows_disabled;
// The ink contour: the mesh again, puffed out along its normals, back faces only.

uniform vec3 ink : source_color = vec3(0.02, 0.016, 0.06);
uniform float width : hint_range(0.0, 0.05) = 0.009;
uniform float reference_distance : hint_range(1.0, 30.0) = 7.0;

void vertex() {
	// Partly follow distance: steady up close, never vanishing far away.
	float away = length((MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).xyz);
	VERTEX += normalize(NORMAL) * width * clamp(away / reference_distance, 0.45, 2.5);
}

void fragment() {
	ALBEDO = ink;
}
