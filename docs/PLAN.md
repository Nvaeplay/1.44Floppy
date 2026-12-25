# 1.44 Floppy — Visual Identity & Architecture Plan

## Active Direction — Milestone V1: 2.5D Dark-Fantasy Storybook Wizard World (`game/world3d/`)

Priority: lock in the game's **visual identity, atmosphere, character proportions, and movement charm** inside a small, explorable 3D dark-fantasy castle-approach courtyard populated by charming 2D illustrated little wizards — before layering storyline, enemies, or deeper gameplay mechanics.

### 1. Art Direction — 3D World + 2D Illustrated Characters
- **Perspective:** True 3D environment (`Node3D`, Godot **4.7.2** `Forward Plus`) viewed from a slightly angled top-down 3/4 perspective (`Camera3D`, `fov = 34°`, pitch `~ -36°`) for natural depth scaling and tangible volume without photorealism.
- **2.5D Integration:** Multi-part 2D illustrated wizard puppets rendered inside transparent `192×256` `SubViewport`s onto upright `BILLBOARD_FIXED_Y` `Sprite3D` billboards that receive real 3D lighting, cast soft 3D shadows (`ALPHA_CUT_OPAQUE_PREPASS`), and sit atop soft grounded contact shadows with tiny carried lantern lights.
- **Atmosphere & Palette (synthesized from the 5 reference images):**
  - Stormy slate moorland, weathered Gothic stonework, mossy crags, winding wet moonlit cobblestone path, and dark reflective stream/pond: `#080C14`, `#141D2B`, `#283548`, `#56657A`, silver-blue moonlight highlights `#B7C8DC`.
  - Towering Gothic castle keep & conical slate spires perched above rocky cliffs with warm glowing amber mullioned windows: `#F5A631`, `#FFD875`, `#FFF1C2`.
  - Painterly *Starry Night* night sky (`starry_night_sky.gdshader`): deep midnight-indigo zenith, subtle swirling teal/cobalt/gold brushstroke eddies, twinkling stars, drifting storm clouds, and a luminous pale-gold/silver moon.
  - Flickering wrought-iron hanging lanterns swaying in the night air + cozy stone campfire/brazier cluster contrasting warm amber pools against cool moonlit shadows, foreground gnarled branching trees for silhouette framing and occlusion, drifting low valley mist, and pale floating stardust/fireflies.

### 2. Character Design — 3 Small, Whimsical, Original *Fantasia*-Inspired Wizards
- **Proportions:** Compact hobbit-like silhouette — oversized head, huge crooked pointed wizard hat, short stubby legs, wide bell-shaped flowing robes with oversized swinging sleeves, embroidered golden stars, crescent moons, and celestial patterns; dark-storybook colorways that feel endearing and slightly mysterious inside the gloom.
- **Trio (no direct copies, original silhouettes):**
  1. **Indigo Star-Bearer (default):** Midnight-indigo robe (`#19284C`) with golden stars & crescent moons, holding a tiny glowing brass lantern.
  2. **Plum Moon-Reader:** Deep oxblood-plum robe (`#3B1728`) with silver-gold moon phases, wide droopy hat & rune wand.
  3. **Pine Constellation-Keeper:** Deep pine-teal robe (`#153238`) with starlight constellations & curled pointed hat, holding a star-twig.
- **Directional Views:** Front, side (mirrored left/right), and back presentation so walking toward vs. away from the camera shows expressive blinking eyes peeking beneath the hat brim vs. the starry cloak back.

### 3. Character Movement & Animation Personality
- **Signature pigeon-like walking head bob:** Asymmetrical forward-thrust / gentle pull-back horizontal head motion synchronized to rapid, compact hobbit steps, paired with a gentle vertical bounce.
- **Secondary motion:** Phase-lagged spring nod on the floppy oversized hat tip, swinging oversized sleeves, gentle robe sway, and rapid pattering tiny boots.
- **Idle life:** Soft breathing chest/robe rise-and-fall, subtle periodic idle head bob/tilt, occasional blinking eyes beneath the hat brim, and gentle lantern sway.
- **Companion parade (`F`):** The other two little wizards patter along behind the active wizard with offset pigeon head bobs.

### 4. Inspection Controls (Minimal Hideable Legend — No Combat/HUD Clutter)
| Key | Action |
|---|---|
| `WASD` / Arrows | Walk courtyard, stone steps, arched bridge, and moorland path |
| `1` / `2` / `3` | Camera presets: Storybook 3/4 Follow · Close-Up Head-Bob Showcase · Wide Castle & Moon Vista |
| `Q` / `E` / Mouse Wheel | Smooth zoom in / out |
| `V` | Cycle active wizard |
| `F` | Toggle companion follow parade |
| `Tab` | Toggle subtle stylized pixel-storybook post-filter vs. crisp illustrated render |
| `H` | Hide / show tiny controls legend |
| `R` | Reset position |
| `Esc` | Quit |

### File Map (`game/world3d/`)
```text
game/
  project.godot                        # 1280x720 Forward Plus, main scene = res://world3d/storybook_courtyard.tscn
  world3d/
    storybook_courtyard.tscn           # Root Node3D scene
    scripts/
      storybook_materials.gd           # Procedural painterly stone/cobble/moss/slate/bark/foliage/iron/window PBR textures
      environment_builder.gd           # Sculpted ~36x36m terrain, height sampler, stream, arched bridge, stairs, castle, crags, trees, lanterns, brazier, mist, fireflies
      wizard_puppet_2d.gd              # 192x256 procedural 2D cut-out rig (pigeon head bob, hat lag, sleeve swing, breathing, blinking)
      wizard_actor_3d.gd               # SubViewport -> BILLBOARD_FIXED_Y Sprite3D wrapper, shadow, lantern, terrain follow, collision, companion AI
      storybook_camera.gd              # Angled 3/4 Camera3D (fov 34, pitch -36 deg), smooth follow, zoom, 3 presets
      courtyard_main.gd                # WorldEnvironment, moonlight, fog, bloom, ACES, 3 wizards, minimal hideable legend & controls
    shaders/
      starry_night_sky.gdshader        # shader_type sky; painterly swirling night sky, stars, storm clouds, moon
      moonlit_water.gdshader           # shader_type spatial; dark reflective stream with moonlight ripples & lantern glints
      valley_mist.gdshader             # shader_type spatial; drifting low ground mist with soft edge/height fade
      pixel_storybook_post.gdshader    # shader_type canvas_item; optional Tab-toggled subtle pixel/grain overlay
    tests/
      verify_world3d.gd                # Headless verification harness
```

---

## Preserved Earlier Builds (Untouched)
- **Archived M1 2D oblique slice:** `game/scenes/main.tscn` (+ `game/scripts/`, `game/shaders/`, `game/tests/verify_slice.gd`). Verified `98 passed, 0 failed` headlessly. Still runnable via `godot --path game res://scenes/main.tscn`.
- **Original 91,648-byte Win32 C + Zig jam build:** `src/main.c`, `tools/build.ps1`, `tools/size.ps1`, `build/floppy.exe`, `CLAUDE.md`, `README.md`, `SIZE.md`. Untouched.

---

## Milestones
- **V1 (Current):** Explorable 2.5D storybook dark-fantasy castle-approach courtyard + 3 little *Fantasia*-inspired hobbit wizards with pigeon head bob & idle breathing.
- **V2 (Next after user visual review):** Tune look/proportions/lighting/extra requested animations; add storytelling beats or world landmarks.
- **V3:** Layer gameplay systems, puzzle/encounter mechanics, and audio once visual identity is locked.
- **V4:** Release export & `scripts/deploy.ps1` to `%LOCALAPPDATA%\Programs\1.44Floppy\`.
