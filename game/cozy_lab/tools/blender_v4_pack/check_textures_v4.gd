extends SceneTree
## Raw PNG validation of the v4 texture sets, independent of the editor's import cache.
## godot --headless --path game --script res://cozy_lab/tools/blender_v4_pack/check_textures_v4.gd
const DIR := "res://cozy_lab/assets/textures_v4/"
const SIZE := 512
const SETS := {
	"tex_runic_flagstone": true, "tex_starlit_heather": false, "tex_amethyst_vein_rock": true,
	"tex_oracle_tapestry": false, "tex_sector_zero_obsidian": true, "tex_glow_moss_bark": true,
}
## Wrap step over the busiest interior step. Chance alone can nudge past 1.
const SEAM_LIMIT := 1.1
var errors := 0
var maps := 0

func expect(ok: bool, what: String) -> void:
	if not ok:
		errors += 1
		printerr("FAIL ", what)

func _init() -> void:
	var wanted := {}
	for key: String in SETS:
		var kinds := ["albedo", "normal", "roughness"]
		if SETS[key]: kinds.append("emissive")
		for kind: String in kinds:
			wanted["%s_%s.png" % [key, kind]] = true
			verify("%s_%s.png" % [key, kind], kind)
	for file in DirAccess.get_files_at(DIR):
		expect(not file.ends_with(".png") or wanted.has(file), "unexpected map " + file)
	print("textures_v4 | ", SETS.size(), " sets | ", maps, " maps | ", errors, " errors")
	quit(int(errors != 0))

func verify(file: String, kind: String) -> void:
	var img := Image.load_from_file(ProjectSettings.globalize_path(DIR + file))
	expect(img != null and not img.is_empty(), file + " does not load")
	if img == null or img.is_empty(): return
	maps += 1
	expect(img.get_size() == Vector2i(SIZE, SIZE), "%s is %s" % [file, img.get_size()])
	if img.get_size() != Vector2i(SIZE, SIZE): return
	img.convert(Image.FORMAT_RGB8)
	var px := img.get_data()
	var lo := 255
	var hi := 0
	for v in px:
		lo = mini(lo, v)
		hi = maxi(hi, v)
	expect(hi - lo > 40, "%s is flat (%d..%d)" % [file, lo, hi])
	if kind == "normal":
		var bad := 0
		for i in range(0, px.size(), 3):
			var n := Vector3(px[i], px[i + 1], px[i + 2]) / 127.5 - Vector3.ONE
			if absf(n.length() - 1.0) > .02 or n.z <= 0: bad += 1
		expect(bad == 0, "%s has %d bad normals" % [file, bad])
	if kind == "emissive":
		expect(lo == 0 and hi > 120, "%s range %d..%d" % [file, lo, hi])
	var seam := maxf(ratio(px, 3, SIZE * 3, SIZE), ratio(px, SIZE * 3, 3, SIZE))
	# Control: the same map cropped to 448 px no longer wraps, so it shows what a cut scores.
	var cut := maxf(ratio(px, 3, SIZE * 3, 448), ratio(px, SIZE * 3, 3, 448))
	expect(seam <= SEAM_LIMIT, "%s seam %.2f" % [file, seam])
	print("%-40s %dx%d  seam %.2f  (cut control %.2f)" % [file, img.get_width(), img.get_height(), seam, cut])

## RMS step from the last line back to the first, over the largest step between interior lines.
func ratio(px: PackedByteArray, step: int, line: int, span: int) -> float:
	var top := 0.0
	var wrapped := 0.0
	for k in span:
		var a := k * step
		var b := ((k + 1) % span) * step
		var sum := 0
		for j in range(0, SIZE, 2):
			var o := j * line
			for c in 3:
				var d := px[a + o + c] - px[b + o + c]
				sum += d * d
		if k == span - 1: wrapped = sqrt(sum)
		else: top = maxf(top, sqrt(sum))
	return wrapped / maxf(top, .001)
