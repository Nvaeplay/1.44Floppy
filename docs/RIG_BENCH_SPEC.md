# 1.44 Floppy — A/B Character-Rig Test Bench Spec

## Purpose

Settle empirically — before building any castle environment or committing to a character pipeline — whether **Rig A (Layered Articulated 2D + normal maps)** or **Rig B (Stylized Illustrated 3D + ink outline + stepped-frame toggle)** best captures the primary wizard reference, lighting response, pigeon head-bob kinematics, ramp grounding, and scalability.

---

## 1. Primary Reference Deconstruction (Rightmost Cloaked Crystal-Staff Wizard)

- **Compact hobbit-wizard height:** `H = 1.35 m`
- **Proportion breakdown (`0.00` ground → `1.00` crooked hat tip):**
  - **Boots / hem clearance (`0.00–0.06`):** Wide cloak nearly kisses stone; tiny dark boots peek out on steps.
  - **Conical draped cloak & torso (`0.04–0.62`):** Hem diameter `~0.62 × H`, shoulder width `~0.34 × H`, 3–4 vertical fabric fold ridges.
  - **Wide draped bell sleeves (`0.38–0.56`):** Right sleeve reaches outward to grip the staff.
  - **Tucked shadowed head under brim (`0.58–0.70`):** Deep velvet shadow from the back; shadowed face + two warm-lit blinking eyes peeking beneath the brim from front / 3/4-front.
  - **Oversized crooked pointed hat (`0.64–1.00`):** **`~36%` of total height**; wide wavy brim `~0.46 × H` wide; tall tapered crown bending into a crooked hooked tip in the upper third.
- **Hero Back Emblem:** Large golden-amber crescent moon (`~0.16 × H` tall) centered on the lower-middle cloak back (`0.22–0.48`), flanked by crisp 8-point & 4-point golden starbursts along the hem and shoulders.
- **Gnarled Crystal Staff:** `~1.08 × H` (`~1.46 m`, slightly taller than the hat tip), twisted dark wood with crooked cradle prongs holding a faceted glowing electric-cyan crystal with soft aura.
- **Dual-Light Palette Ratios:**
  - Cloak & twilight shadow base: `#07061A`, `#101038`, `#1C1B5E`, `#2E2480`
  - Left warm lantern key light: `#FF6B1A`, `#FF9E2C`, `#FFD86B`
  - Right cyan crystal rim light: `#1CA8FF`, `#4CE0FF`, `#C8F8FF`
  - Sky / moonlit violet-indigo ambient: `#181A4A`, `#3C1C8C`, `#5E2AC4`
  - Cloak embroidery gold: `#E89B24`, `#FFD058`

---

## 2. Shared Kinematics & Second-Order Spring Dynamics

Both rigs are driven by the exact same kinematics & spring outputs every fixed tick (`60 Hz`):

- **Avian hold-and-thrust pigeon head bob (NOT a sine wave):**
  - Rapid compact hobbit cadence: `~2.4` steps/s at `2.4 m/s`.
  - Asymmetrical step curve: `~58%` stance **hold phase** (world head speed near zero while the body advances underneath) + `~42%` **forward-thrust phase** (rapid forward snap peaking `> 2×` body speed + gentle vertical footfall bounce).
  - Clean blend to gentle idle breathing & periodic eye blinks on stop.
  - Configurable intensity presets via `B`: `Subtle` / `Standard` / `Exaggerated`.
- **Second-order spring-damper solver (`f, zeta, r`):**
  - **Crooked hat-tip nod:** `f = 3.2`, `zeta = 0.42`, `r = 0.5`
  - **Cloak hem sway:** `f = 2.4`, `zeta = 0.58`, `r = 0.0`
  - **Gnarled staff inertial lag:** `f = 2.8`, `zeta = 0.52`, `r = 0.2`
  - All react directly to real world velocity, abrupt stops, and sharp turns.

---

## 3. A/B Test Bench Design (`game/rig_bench/`)

- **Minimal Stage (`bench_stage.gd`):**
  - `16×16 m` moonlit dark-indigo cobbled floor.
  - One `15°` stone ramp rising `0.0 m → 1.1 m`.
  - One swaying warm amber wrought-iron lantern on the left of the walk-by lane (`OmniLight3D`, shadows enabled).
  - Cool violet-indigo moonlit `DirectionalLight3D` (shadows enabled).
  - Dark twilight `WorldEnvironment` (subtle bloom + indigo atmospheric fog).
  - Zero castle clutter, zero enemies, zero combat/dialogue HUD.
- **Rig A (`rig_a_layered_2d.gd` + `wizard_layers_2d.gd`):**
  - 4 independent articulated 2D layers: feet, cloak/torso, head/hat (+ articulated crooked hat tip), gnarled crystal staff with dynamic front/back Z-order across 8 directions (5 unique views + horizontal mirror).
  - Synchronized `256×256` **diffuse `SubViewport` + tangent-space normal-map `SubViewport`** mapped onto an upright `BILLBOARD_FIXED_Y` `QuadMesh` (`StandardMaterial3D`, `normal_enabled = true`, `ALPHA_SCISSOR`, real shadow casting) + soft contact shadow + carried cyan crystal `OmniLight3D`.
- **Rig B (`rig_b_illustrated_3d.gd` + `wizard_mesh_3d.gd`):**
  - Compact stylized low-poly procedural 3D wizard (`~900–1,400` tris): fluted bell cloak with hand-inked starry/crescent-moon procedural texture, stubby boots, wavy brim + articulated crooked hat tip, gnarled wood staff + faceted cyan crystal.
  - Shaded with `toon_ink_3d.gdshader` (stepped cel + subtle cross-hatch shadow + dual warm/cyan rim) + `ink_outline_hull.gdshader` (`next_pass` inverted-hull ink contour).
  - Live toggleable **pose-stepping clock** (`12 / 15 / 60 fps`) via `T`.

### Synced Controls (`bench_main.gd`)
| Key | Action |
|---|---|
| `WASD` / Arrows | Move both rigs identically |
| `Space` | Auto-demo loop (360° turntable → amber lantern walk-by → 15° ramp climb → abrupt stop spring settle → idle) |
| `1` / `2` / `3` | Camera presets (3/4 gameplay · close-up bob inspector · ramp/side light view) |
| `Q` / `E` / Wheel | Smooth zoom |
| `T` | Cycle Rig B pose stepping (`12 / 15 / 60 fps`) |
| `B` | Cycle pigeon bob intensity (`Subtle / Standard / Exaggerated`) |
| `G` | Toggle subtle stipple/pixel post-pass (`stipple_post.gdshader`) |
| `M` | Cycle instance stress mode (`1v1` / `20× Rig A` / `20× Rig B`) |
| `H` | Hide / show telemetry & legend |
| `R` | Reset position |
| `Esc` | Quit |

---

## 4. Five Objective Checks (`game/rig_bench/tests/verify_rig_bench.gd`)

1. **360° / 8-way turnaround:** Crescent moon visibility, staff-vs-cloak occlusion, and discrete silhouette-snap count.
2. **Dual-light walk-by:** Normal-mapped Rig A vs. cel+outline Rig B under swaying warm amber lantern + carried cyan crystal light.
3. **Kinematics telemetry:** Verify asymmetrical hold-and-thrust curve vs. sine wave, zero foot sliding on stop, damped spring settle without ringing, idle breathing, and Rig B pose-stepping cadence (`12/15/60 fps`).
4. **15° ramp & shadow grounding:** Foot sole height error `≤ 0.005 m`, shadow continuity, and billboard plane slope-clipping measurement.
5. **20-instance benchmark:** `20× Rig A` vs. `20× Rig B` — exact `SubViewport` count, estimated offscreen VRAM, node/surface counts, and headless step time (`ms/tick`).

---

## Preserved Earlier Files (Untouched)
- Original 91,648-byte Win32 C + Zig jam build: `src/`, `tools/`, `build/floppy.exe`, `CLAUDE.md`, `README.md`, `SIZE.md`.
- Archived M1 2D oblique slice: `game/scenes/main.tscn`, `game/scripts/`, `game/shaders/`, `game/tests/`.
- Prior shader drafts: `game/world3d/shaders/`.
