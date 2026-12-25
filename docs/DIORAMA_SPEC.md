# 1.44 Floppy — Isometric Pixel-3D Wizard Diorama Spec (`game/diorama/`)

## 1. Visual North Star
- **Base reference:** Uploaded isometric purple/cobalt/amber pixel-art island diorama (`moon face disregarded`).
- **Backdrop:** Deep midnight indigo-black void with subtle faint stars (`#090518` → `#120A2E`).
- **Target renderer:** Godot **4.7.2** (`Forward Plus`), **pixel-locked orthographic 3D** inside a **`480×270`** internal `SubViewport` integer-scaled to `1280×720+` (zero mixels, sub-texel camera-axis snapping).
- **Outline & reveal:** Screen-space **1-pixel depth + normal outline** pass at `480×270` (`#120826`) + live **`Tab` Phosphor Circuit Reveal** (purple stone → dark obsidian-emerald with etched hex/circuit seams, cobalt falls & cyan crystals → data-cyan/green, warm amber lanterns & windows stay terminal-amber, crimson exempt).
- **Scope:** Zero combat, enemies, or dialogue clutter; architected cleanly so the remaining 2 wizards, spells, enemies, and Hacker Man plug in later.

---

## 2. Locked Diorama Palette (Hex)

| Group | Darkest → Brightest |
|---|---|
| **Void / Ink Outline** | `#090518`, `#120826`, `#1E103B` |
| **Amethyst Stone & Cobble** | `#2B184F`, `#3D236B`, `#543987`, `#7A5EB0`, `#A48AD4` |
| **Purple Canopy & Flora** | `#4E138A`, `#6A1BB2`, `#9E29E8`, `#CC4CFF`, `#EE8BFF` |
| **Twisted Plum Bark** | `#2D142C`, `#4D2442`, `#7D4456`, `#B56E6E` |
| **Cobalt Water & Foam** | `#0A1F9E`, `#1448E8`, `#2690FF`, `#7CEEFF`, `#E0FCFF` |
| **Ice-Cyan Crystals** | `#0E6ED6`, `#24C8FF`, `#8CF0FF`, `#FFFFFF` |
| **Amber Lanterns & Windows** | `#B83B08`, `#F27410`, `#FFC828`, `#FFF5A0` |
| **Wizard Royal Violet & Gold** | `#3B1285`, `#5E22C4`, `#8B3CF2`, `#C07BFF` · gold `#E09818`, `#FFD648` |
| **Reveal Phosphor / Circuit** | `#040B08`, `#0A2619`, `#125937`, `#22B86B`, `#68FFAE` · amber `#FFA624`, `#FFE166` |

---

## 3. Baked Asset Paths (`game/diorama/assets/textures/`)
All textures are nearest-filtered crisp PNGs baked to the exact palette above:
- `foliage.png` (128×128, seamless purple/magenta pixel leaf clusters)
- `cliff_stone.png` (128×128, seamless stratified amethyst cliff rock)
- `cobble.png` (128×128, seamless purple bevelled cobblestones)
- `bark.png` (128×128, seamless twisted plum-umber tree bark)
- `castle_brick.png` (128×128, seamless dark Gothic purple-slate castle masonry)
- `wizard_cloak.png` (256×128, pixel-exact royal-violet cloak wrap with bold golden crescent moon centered on lower back & 4-point golden stars along hem + gold trim)
- `castle_window.png` (64×96, pixel-exact warm glowing amber Gothic arched mullioned window)
- `lantern_pane.png` (32×32, pixel-exact warm glowing amber gridded lantern glass)
- `crystal_facet.png` (64×64, pixel-exact faceted ice-cyan glowing crystal shading)

---

## 4. Shared Island Coordinate Contract (2:1 Isometric Canonical View)

Camera canonical yaw = `45°` (looking toward `-X, -Z`, so **bottom-left / South-West** is foreground overlook, **top-right / North-East** is elevated Gothic castle!).
- **World origin `(0, 0, 0)`:** Center of the **arched stone lantern bridge** spanning the cobalt river!
- **Walkable Island Bounds:** Roughly circular/octagonal floating island radius `~11.5 m` (inside `[-11.5, +11.5]` X and Z).
- **Elevation Tiers (ascending cleanly from SW foreground → NE castle so nothing foreground blocks sightlines):**
  - **River Water Surface:** `y = -1.60 m` (lower basin SE) and `y = -0.25 m` (upper basin NW behind upper waterfall) and `y = -2.40 m` (bottom splash pool SE below lower waterfall).
  - **SW Overlook Plateau (Player Spawn):** Centered around `(-4.8, 0.0, +4.8)`, flat terrace at `y = 0.0 m`. Spawn point: `Vector3(-4.8, 0.0, 4.8)` facing NE (`yaw = -135°` or toward bridge `Vector2(1, -1)`). Stone pedestal lantern sits at `(-6.2, 0.0, +3.6)`.
  - **Arched Stone Bridge:** Connects SW bank `(-2.8, 0.0, +2.8)` to central landing `(+2.2, 0.35, -2.2)` along the SW→NE diagonal (`u = (x - z) * 0.7071`), arching gracefully up to peak `y = +0.72 m` at `(0, 0)` with 5 glowing warm amber stone lanterns lining the parapets!
  - **Central Waterfall Landing:** `(+2.2, 0.35, -2.2)` to `(+4.2, 0.35, -3.4)`, flanked by the upper waterfall on the NW (`(-1.0, -0.25 → -1.60, -2.8)`) and the lower waterfall plunging on the SE (`(+3.4, -1.60 → -2.40, +0.4)`).
  - **Curving Stone Steps:** Ascend smoothly from `(+3.2, 0.35, -3.2)` up to the castle terrace `(+5.4, 1.85, -5.4)` (slope `~25°`, walkable smoothly!).
  - **NE Castle Terrace & Compact Gothic Castle:** Terrace at `y = 1.85 m` around `(+5.5, 1.85, -5.5)` with castle doorway threshold at `(+6.4, 1.85, -6.4)` and compact multi-spire Gothic castle behind it (`(+7.4, 1.85, -7.4)`), burning warm amber mullioned windows & doorway!
  - **Landmarks framing the loop:**
    - Hero gnarled purple-canopy tree on West cliff (`(-6.2, 0.25, -1.2)`), secondary purple tree on East cliff (`(+6.6, 0.40, +1.8)`), smaller purple trees framing the castle (`(+2.8, 1.85, -7.8)`, `(+8.4, 1.85, -3.8)`).
    - Glowing ice-cyan crystal clusters on cliff ledges (`(-4.2, 0.05, +1.2)`, `(+1.6, -1.55, +4.2)`, `(+7.2, 0.45, +4.0)`, `(+7.6, 1.85, -2.4)`, `(+2.0, 1.85, -6.2)`).

---

## 5. Module Contracts (Disjoint Parallel Ownership)

### Builder 1 — Island Environment (`game/diorama/scripts/`)
Files owned:
- `diorama_palette.gd`: All locked hex `Color` constants + texture loader helper (`load_tex(name: String) -> Texture2D` loading from `res://diorama/assets/textures/<name>.png` with fallback if needed).
- `island_layout.gd`: Pure deterministic math/queries (`static` or instance):
  - `const SPAWN_POS := Vector3(-4.8, 0.0, 4.8)`
  - `const CASTLE_DOOR_POS := Vector3(6.4, 1.85, -6.4)`
  - `get_ground_height(x: float, z: float) -> float` (returns exact walkable surface Y across SW terrace, arched bridge deck, central landing, curving stone stairs, and NE castle terrace!)
  - `is_walkable(x: float, z: float) -> bool` (true strictly on paths/terraces/bridge/stairs; false in water, off-cliff void, castle footprint, tree trunks, large crystal clusters, lanterns!)
  - `is_solid_bolt_obstacle(pos: Vector3) -> bool` (true when a flying cyan bolt hits cliffs, castle walls, bridge parapets, or tree trunks).
  - `is_near_castle_door(pos: Vector3) -> bool` (within `1.4 m` of `CASTLE_DOOR_POS`).
- `island_builder.gd` (`extends Node3D`): Builds all island terrain meshes (layered faceted amethyst cliff blocks, bevelled purple cobblestone path, curved arched stone bridge with voussoirs & 5 lantern parapets, curving stone stairs, compact Gothic castle with conical purple slate spires & glowing warm amber windows/door, cobalt river basins + tiered waterfall chutes + splash foam rings). Exposes `var castle_door_light: OmniLight3D`, `var reveal_materials: Array[ShaderMaterial]`, `set_reveal(amount: float)`, and `step(dt: float)` to animate waterfalls, water ripples, and warm lantern flicker.
- `island_props.gd` (`extends Node3D`): Builds hero gnarled purple-canopy tree + secondary trees (twisted plum trunks/branches + clustered purple pixel foliage puffs that sway gently), faceted ice-cyan crystal clusters (glowing + subtle cyan `OmniLight3D`s), foreground stone pedestal lantern, purple cliffside flora tufts, and drifting pale stardust/firefly particles. Exposes `set_reveal(amount: float)` and `step(dt: float)`.

### Builder 2 — Hero Purple Wizard & Staff Bolt (`game/diorama/scripts/`)
Files owned:
- `spring_dynamics.gd`: Second-order spring-damper solver `(f, zeta, r)`.
- `wizard_kinematics.gd`: Tuned compact hobbit locomotion!
  - `WALK_SPEED = 1.9` m/s, **`CADENCE = 4.5` steps/s** (`step_length ≈ 0.422 m` — crisp quick hobbit steps!), `HOLD = 0.56` → natural tucked-over-shoulders pigeon head reach (`~0.16–0.21 m` on `Standard`, never lunging past shoulders!).
  - `BOB_NAMES = ["Subtle", "Standard", "Exaggerated"]`, `BOB_INTENSITY = [0.42, 0.80, 1.15]`, `BOB_RISE = [0.015, 0.026, 0.042]`.
  - Second-order springs for crooked hat tip, cloak sway, staff lag + idle breathing + blinking + zero foot slide on stops & slopes.
  - Exposes `height_at: Callable`, `can_walk: Callable`, `teleport()`, `step(dt, wanted_vel)`, telemetry fields (`world_head_pos`, `head_local_offset`, `bob_y`, `hat_tip_lean`, `cloak_sway`, `staff_lag`, `foot_pos`, `breath_offset`, `blink_amount`, `is_walking`, `step_count`, `bob_preset`).
- `wizard_mesh.gd` (`extends Node3D`): Compact `1.28 m` chibi/hobbit-proportioned royal-violet 3D wizard matching the reference: crooked pointed hat with gold band, fluted sweeping violet cloak UV-mapped to `wizard_cloak.png` (bold golden crescent moon + 4-point stars!), tiny dark boots, tucked shadowed head with blinking warm eyes, slender wooden staff topped with a bright faceted glowing cyan diamond crystal. Supports `set_reveal(amount: float)` (shifts indigo/violet toward phosphor while keeping crimson exempt if ever present).
- `wizard_controller.gd` (`extends Node3D`): Wraps `wizard_mesh.gd` + `wizard_kinematics.gd`, default **`pose_fps = 15`** (`POSE_RATES = [12, 15, 60]`, `cycle_pose_rate()`, `cycle_bob()`), contact shadow, carried cyan crystal `OmniLight3D`, `cast_pose_timer` (raises staff slightly when firing a bolt), `apply_input(dt, move_world_xz, cast_pressed)`.
- `staff_bolt.gd` (`extends Node3D`): Cyan crystal sparkle/bolt spawned from the staff crystal tip on `Z`/`Space` (`~0.35 s` cooldown), flies forward at chest height with a dynamic cyan `OmniLight3D` illuminating purple cliffs & bridge, trailing pixel sparkles, and bursting into cyan spark motes on obstacle impact or max range (`8.5 m`).

### Builder 3 — Shaders & Pixel-Locked Isometric Camera (`game/diorama/shaders/` + `scripts/iso_camera.gd`)
Files owned:
- `shaders/toon_pixel_surface.gdshader` (`shader_type spatial; render_mode cull_back;`): Stepped 3-band pixel-art cel shading over nearest-filtered `albedo_tex` (`filter_nearest`), subtle warm/cyan rim lighting, and **`uniform float reveal : hint_range(0.0, 1.0)`** that smoothly shifts purple stone/foliage into dark obsidian-emerald with crisp procedural hex/circuit grid seams on world faces while preserving amber warm lights and crimson hues!
- `shaders/cobalt_water.gdshader` (`shader_type spatial;`): Deep electric-cobalt river surface with animated stylized pixel ripples, concentric splash rings around waterfall bases, shimmering vertical warm-amber lantern reflection streaks, and `reveal` shift to glowing data-cyan/emerald circuit stream.
- `shaders/waterfall.gdshader` (`shader_type spatial; render_mode cull_disabled;`): Scrolling vibrant blue-to-white-cyan pixel-stepped waterfall cascade with foamy crest & splash base, shifting to bright streaming data-cyan/green on `reveal`.
- `shaders/crystal_glow.gdshader` (`shader_type spatial;`): Faceted ice-cyan glowing crystal shader with crisp bright edge highlight, pulsing inner core, and `reveal` shift to phosphor data-cyan/green.
- `shaders/starfield_backdrop.gdshader` (`shader_type sky;`): Deep midnight indigo-black void (`#090518` → `#120A2E`) with subtle crisp twinkling pixel stars (NO moon face!), shifting to faint dark-emerald terminal grid void on `reveal`.
- `shaders/pixel_outline_reveal.gdshader` (`shader_type spatial; render_mode unshaded, depth_test_disabled, depth_draw_never, cull_disabled;` — OR full-screen post-process quad attached to `Camera3D` sampling `hint_depth_texture`, `hint_normal_roughness_texture`, `hint_screen_texture` at the `480×270` `SubViewport` resolution!):
  - Draws crisp **1-pixel dark-indigo (`#120826`)** outlines where neighbor depth or normal jumps exceed thresholds (only drawing outer/convex dark edges cleanly without turning flat floors noisy!).
  - Applies subtle dark-fantasy color-harmony polish & subtle reveal scanline sheen when `reveal > 0.0`.
  - **CRITICAL GODOT 4.7 DETAIL:** Full-screen 3D post-process quad (`QuadMesh` `2×2` with `extra_cull_margin = 16384.0`, `POSITION = vec4(VERTEX.xy, 1.0, 1.0)` in `vertex()`, sampling `hint_depth_texture`, `hint_normal_roughness_texture`, `hint_screen_texture`) runs *inside* the `480×270` `SubViewport`, giving true native 1-pixel outlines at exact `480×270` resolution!
- `scripts/iso_camera.gd` (`extends Node3D`): Manages `Camera3D` (`PROJECTION_ORTHOGONAL`), true 2:1 isometric angle (`pitch = -30.0°`, canonical `yaw = 45.0°`), **`Q`/`E` 90° snap-rotate** (4 cardinal isometric angles `45°, 135°, 225°, 315°` with snappy transition), **`1`/`2`/`3` zoom presets** (`size = 6.5` Close Wizard · `size = 11.5` Gameplay · `size = 18.5` Full Island Overview), and **sub-texel pixel-snapping** along camera right/up axes at `480×270` so translating the camera NEVER shimmers pixels! Also owns the attached `pixel_outline_reveal` full-screen post quad and exposes `set_reveal(amount: float)`, `rotate_step(dir: int)`, `set_zoom_preset(idx: int)`, `world_move_from_input(input_2d: Vector2) -> Vector2`.

### Integrator (Stage 4) — `diorama.tscn`, `diorama_main.gd`, `project.godot`, `tests/verify_diorama.gd`
- Wires `SubViewportContainer` (integer-scaled `480×270`) → `SubViewport` (`480×270`, nearest filter) → `WorldEnvironment` (`starfield_backdrop.gdshader`, subtle glow, ACES), `DirectionalLight3D` (moonlit shadows), `IslandBuilder`, `IslandProps`, `WizardController`, `IsoCamera`, `StaffBolt` pool, and crisp outer `CanvasLayer` minimal hideable controls legend (`H`).
- Controls: `WASD`/Arrows move · `Z`/`Space` cyan staff sparkle/bolt · `Tab` Phosphor Circuit Reveal toggle · `Q`/`E` 90° snap-rotate · `1`/`2`/`3` zoom presets · `T` `12/15/60 fps` pose rate · `B` bob intensity · `H` hide legend · `R` reset · `Esc` quit.
- Full headless verification suite (`verify_diorama.gd`) checking all scripts, shaders, baked textures, island loop walkability (spawn → bridge → stairs → castle door), tuned compact pigeon bob telemetry (confirming head reach is tucked `< 0.25 m`!), staff bolt cast, 90° camera snap-rotate, pixel-snapping, `Tab` reveal toggle, and untouched 91,648-byte `build/floppy.exe`.
