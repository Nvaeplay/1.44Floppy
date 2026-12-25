shader_type canvas_item;
// Normal-mapped diffuse plus a grazing-edge rim, for everything that moves.
//
// NORMAL arrives already unpacked from the CanvasTexture normal map: x right,
// y DOWN (screen space), z toward the viewer. LIGHT_DIRECTION is a unit vector
// from the pixel to the light in that same space, with z supplied by
// PointLight2D.height.

uniform vec3 rim_color : source_color = vec3(0.90, 0.11, 0.63);
uniform float rim_strength : hint_range(0.0, 4.0) = 1.4;
uniform float rim_power : hint_range(0.5, 8.0) = 1.6;
// How much of the rim takes the light's own colour instead of rim_color.
uniform float rim_light_mix : hint_range(0.0, 1.0) = 0.5;
uniform float wrap : hint_range(0.0, 1.0) = 0.25;
// Unlit blacklight on upward-facing edges, so a figure separates from the ink
// even where no lamp reaches. CanvasModulate still dims it.
uniform float backlight : hint_range(0.0, 2.0) = 0.8;

float grazing(float nz, float power) {
	return pow(clamp(1.0 - nz, 0.0, 1.0), power);
}

void fragment() {
	// COLOR already holds texture * modulate here.
	float up = clamp(-NORMAL.y, 0.0, 1.0);
	// Empty pixels must stay zero: they have a normal, but nothing to light.
	COLOR.rgb += rim_color * backlight * up * grazing(NORMAL.z, rim_power) * step(0.01, COLOR.a);
}

void light() {
	vec3 n = normalize(NORMAL);
	float ndl = dot(n, LIGHT_DIRECTION);
	float diffuse = clamp((ndl + wrap) / (1.0 + wrap), 0.0, 1.0);

	vec2 to_light = LIGHT_DIRECTION.xy / max(length(LIGHT_DIRECTION.xy), 0.0001);
	float facing = smoothstep(0.0, 0.6, dot(n.xy, to_light));
	vec3 rim_tint = mix(rim_color, LIGHT_COLOR.rgb, rim_light_mix);
	float falloff = max(LIGHT_COLOR.r, max(LIGHT_COLOR.g, LIGHT_COLOR.b));
	vec3 rim = rim_tint * falloff * facing * grazing(n.z, rim_power) * rim_strength;

	LIGHT = vec4((COLOR.rgb * LIGHT_COLOR.rgb * diffuse + rim) * LIGHT_ENERGY, LIGHT_COLOR.a);
}
