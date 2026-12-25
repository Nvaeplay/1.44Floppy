extends Control
## The diorama itself: a 480x270 world shown at whole-number scale, a sharp legend over
## it, and the loop that ties the wizard, island and camera together.
##
## Everything advances in step(), so a test can play the real thing tick by tick.

const Layout := preload("res://diorama/scripts/island_layout.gd")
const Builder := preload("res://diorama/scripts/island_builder.gd")
const Props := preload("res://diorama/scripts/island_props.gd")
const IsoCamera := preload("res://diorama/scripts/iso_camera.gd")
const Wizard := preload("res://diorama/scripts/wizard_controller.gd")
const Bolt := preload("res://diorama/scripts/staff_bolt.gd")

const VIEW := Vector2i(480, 270)
const START_YAW := PI * 0.75        ## north-east, along the bridge
const REVEAL_TIME := 0.9
const AMBIENT := Color("2a1b54")
const AMBIENT_REVEALED := Color("0a2618")

const LEGEND := "WASD / Arrows  walk
Z / Space  cast
Tab  circuit reveal
Q / E  turn the view
1 / 2 / 3  zoom
T  pose rate
B  head bob
R  reset    H  hide    Esc  quit"

var builder: Builder
var props: Props
var wizard: Wizard
var iso_camera: IsoCamera
var bolts: Array[Bolt] = []
var reveal := 0.0                   ## 0 fantasy, 1 circuit
var revealing := false
var sky_clock := 0.0

var _reveal_time := 0.0
var _cast_queued := false

@onready var view: SubViewportContainer = $View
@onready var world: SubViewport = $View/World
@onready var moon: DirectionalLight3D = $View/World/Moon
@onready var environment: Environment = $View/World/WorldEnvironment.environment
@onready var sky_paint: ShaderMaterial = environment.sky.sky_material
@onready var hud: CanvasLayer = $Hud
@onready var legend: Label = $Hud/Legend


func _ready() -> void:
	builder = Builder.new()
	world.add_child(builder)
	props = Props.new()
	world.add_child(props)
	wizard = Wizard.new()
	wizard.name = "WizardController"
	world.add_child(wizard)
	wizard.setup(Layout.get_ground_height, Layout.is_walkable, Layout.SPAWN_POS, START_YAW)
	iso_camera = IsoCamera.new()
	world.add_child(iso_camera)
	iso_camera.jump_to(wizard.visual_position())
	builder.set_visitor(wizard.visual_position())
	_apply_reveal()
	resized.connect(_fit_view)
	_fit_view()
	_write_legend()


func _physics_process(dt: float) -> void:
	var move := Vector2(_held(KEY_D, KEY_RIGHT) - _held(KEY_A, KEY_LEFT), _held(KEY_S, KEY_DOWN) - _held(KEY_W, KEY_UP))
	step(dt, move, _held(KEY_Z, KEY_SPACE) > 0.0)


static func _held(a: Key, b: Key) -> float:
	return float(Input.is_physical_key_pressed(a) or Input.is_physical_key_pressed(b))


## One tick of everything. `move_input` is screen relative: +x right, +y down.
func step(dt: float, move_input: Vector2, cast_pressed: bool) -> void:
	for i in range(bolts.size() - 1, -1, -1):
		bolts[i].step(dt)
		if bolts[i].is_finished():
			bolts[i].queue_free()
			bolts.remove_at(i)

	var shot := wizard.apply_input(dt, iso_camera.world_move_from_input(move_input), cast_pressed or _cast_queued)
	if shot.fired:
		_cast_queued = false
		var bolt := Bolt.new()
		world.add_child(bolt)
		bolt.setup(shot.origin, shot.dir, Layout.is_solid_bolt_obstacle, reveal)
		bolts.append(bolt)

	var goal := float(revealing)
	if _reveal_time != goal:
		_reveal_time = move_toward(_reveal_time, goal, dt / REVEAL_TIME)
		reveal = smoothstep(0.0, 1.0, _reveal_time)
		_apply_reveal()

	var at := wizard.visual_position()
	builder.set_visitor(at)
	builder.step(dt)
	props.step(dt)
	iso_camera.follow_target(at, dt)
	sky_clock += dt
	RenderingServer.global_shader_parameter_set("sky_clock", sky_clock)


## Back to the overlook with the opening view. The reveal and options stay as set.
func reset() -> void:
	for bolt in bolts:
		bolt.queue_free()
	bolts.clear()
	_cast_queued = false
	wizard.reset_to(Layout.SPAWN_POS, START_YAW)
	iso_camera.reset_view()
	iso_camera.jump_to(wizard.visual_position())
	builder.set_visitor(wizard.visual_position())


func _unhandled_input(event: InputEvent) -> void:
	if not (event is InputEventKey and event.pressed and not event.echo):
		return
	match event.physical_keycode:
		KEY_Z, KEY_SPACE:
			# Kept until it fires, so a quick tap between ticks or mid-cooldown still counts.
			_cast_queued = true
		KEY_TAB:
			revealing = not revealing
		KEY_Q:
			iso_camera.rotate_step(-1)
		KEY_E:
			iso_camera.rotate_step(1)
		KEY_1, KEY_2, KEY_3:
			iso_camera.set_zoom_preset(event.physical_keycode - KEY_1)
		KEY_T:
			wizard.cycle_pose_rate()
		KEY_B:
			wizard.cycle_bob()
		KEY_H:
			hud.visible = not hud.visible
		KEY_R:
			reset()
		KEY_ESCAPE:
			get_tree().quit()
		_:
			return
	get_viewport().set_input_as_handled()
	_write_legend()


## Where the view goes in a window: the largest whole multiple that fits, centred.
static func fit_view(window: Vector2i) -> Rect2i:
	var k := maxi(1, mini(floori(float(window.x) / VIEW.x), floori(float(window.y) / VIEW.y)))
	return Rect2i(Vector2i((Vector2(window - VIEW * k) * 0.5).floor()), VIEW * k)


func _fit_view() -> void:
	var fit := fit_view(Vector2i(size))
	var k := roundi(float(fit.size.x) / VIEW.x)
	view.scale = Vector2(k, k)
	view.position = fit.position
	legend.add_theme_font_size_override("font_size", maxi(12, roundi(4.7 * k)))


func _apply_reveal() -> void:
	builder.set_reveal(reveal)
	props.set_reveal(reveal)
	wizard.set_reveal(reveal)
	iso_camera.set_reveal(reveal)
	for bolt in bolts:
		bolt.set_reveal(reveal)
	sky_paint.set_shader_parameter("reveal", reveal)
	environment.ambient_light_color = AMBIENT.lerp(AMBIENT_REVEALED, reveal)


func _write_legend() -> void:
	legend.text = "%s\n\n%s, facing %d\n%d poses a second, %s bob%s" % [LEGEND, iso_camera.get_preset_name(),
		roundi(IsoCamera.YAWS[iso_camera.yaw_index]), wizard.pose_fps, Wizard.Kinematics.BOB_NAMES[wizard.kin.bob_preset],
		"\nCircuit revealed" if revealing else ""]
