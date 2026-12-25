# 1.44 Floppy — Living Development State (`DEV_STATE.md`)

> **Purpose:** Single source of truth for model transitions, overnight `/goal` continuity, and quota-reset handoffs. Update this file at the end of every completed wave or model switch so no context is lost and no work is duplicated.

- **Last Updated:** 2026-12-24 16:37 (local)
- **Active Phase:** **Phase 3 — Cozy 4× Perspective, Art-Style & ASCII Lab COMPLETE & GPU-VERIFIED!** Live `cozy_lab.tscn` wired as main scene (`643` headless checks passing across 5 suites, `0` errors; live RTX 3070 Ti Vulkan `3×3` matrix verified at **`2.6–6.0 ms` / 170–380 FPS**, `0` engine errors!).
- **Preserved Scenes (100% Untouched):**
  - `game/diorama/diorama.tscn` (original art-reference diorama)
  - `game/province/province.tscn` (640 m Bright Sands province + West Bank Beauty Slice)
  - `build/floppy.exe` (`91,648` B / `5.24%`)
- **Active Quota / Routing Status:**
  - `claudeAgent` / `claude-opus-5-6` (`high`): Active (reset at 3:00 PM PT; running Cozy Lab builders).
  - `codex` / `gpt-6.2-sol` (`high`): **Preferred GPT model (user standing preference to manage token usage — prioritize `gpt-6.2-sol` over `gpt-6.3-astra` whenever using GPT for concepts OR development!)**.
  - `codex` / `gpt-6.3-astra`: Deprioritized standby (use only if explicitly requested or Sol unavailable).
  - `antigravity` / `claude-opus-5-5`: Standby (Tier 1 fallback if Opus 5.6 hits quota)
  - `codex` / `gpt-6.2-sol` (`high`): Available & verified (completed 4 concept plates + 2 art bibles)
  - `codex` / `gpt-6.3-astra` (`high`): Standby (Tier 2 fallback for architecture/docs/experiments if all Claude quotas pause)

---

## Preserved Baselines (Verified Untouched)
- **Win32 C Jam Build:** `build/floppy.exe` = `91,648` bytes (`5.24%` of `1,747,560` via `tools/size.ps1`)
- **Artistic Reference Diorama (`game/diorama/`):** `165/165` headless checks passing (`verify_diorama.gd`, `0` engine errors/warnings, `86,793` tris, `15` point lights, 8 production `.glb`s in `game/diorama/assets/models/`)
- **Blender Spike Archive:** All 5 folders intact under `game/diorama/blender_spike/` (`gpt`, `helium`, `neon`, `neon_high`, `opus`)
- **Git Status:** No Git repo initialized yet (deferred until user reviews the base build and approves publishing public)

---

## Completed Deliverables (Look-Dev v2 & Planning)
1. **Concept Plates (`docs/lookdev_v2/concepts/`):**
   - `01_env_river_castle.jpg` (`848,981` B) — Isometric river valley, Grand Gothic Castle center, bridges, violet jungle, foreground cyan Waystone Gateway
   - `03_extraction_storm.jpg` (`762,027` B) — Chibi crescent-moon wizard sprinting past rising torch-skeleton to Waystone Gateway under crimson storm lightning & emerald circuit seams
   - `sol_02_legendary_treeline.png` (`1672×941`) — First-person Legendary treeline combat POV with purple hat brim, cyan crystal staff, 2 *Ghosts 'n Goblins* skeletons, and lurking Hooded Root-Goblin scavenger (`gpt-6.2-sol` High)
   - `sol_04_05_loot_and_satchels.png` (`1672×941`) — 5-tier folklore loot pedestals + 4-tier visible medieval cloth/leather satchel progression on the wizard (`gpt-6.2-sol` High)
   - `sol_06_monolith_and_jungle.png` — NW Fallen Obsidian Monolith Wreck with rib arches & subtle emerald fissures in gnarled violet jungle (`gpt-6.2-sol` High, visually approved)
   - `sol_07_blightmire_and_collegium.png` — SW Stilt-Coven bog hut/boardwalks & SE Arcane Collegium + Aqueduct Cistern (`gpt-6.2-sol` High, visually approved)
2. **Stylized 3D Look-Dev Prototypes (Milestone 0 COMPLETE):**
   - `game/diorama/assets/lookdev_v2/waystone_gateway.glb` (`8,423` tris, `4.39×4.75×4.35 m`, `512×512` painterly PBR, `check_waystone_v2.gd` **ALL CHECKS PASSED**, `waystone_turnaround.png` visually approved!)
   - `game/diorama/assets/lookdev_v2/skeleton_stylized.glb` (`7,956` tris, `1.553 m` tall, 10 bones, 4 stepped 20-track clips, `Torch` local flame `(0.0134, 0.4540, 0.0207)`, `check_skeleton_v2.gd` **RESULT: PASS**, `skeleton_stylized_turnaround.png` visually approved!)
3. **Milestone 1 Completed Deliverables:**
   - **640 m × 640 m Province Terrain, Waterways & Shaders (`game/province/`):** 12 shared `512×512` painterly PNG textures, 3 stylized shaders (`province_terrain`, `province_surface`, `province_water` + `province_common.gdshaderinc`), `province_data.gd`, `province_materials.gd`, `province_relief.gd`, `province_terrain.gd` (`100` `64 m` streamable chunks, `51,200` tris + `StaticBody3D`), `province_water.gd` (`6,012` tris, 4 water tiers + `UpperFall` & `LowerFall`) — `verify_terrain.gd` **ALL OK** (`0` engine errors, all 20 POI pads + 5 Waystones + 4 bridges + 31 roads walkable, `19/19` models load with contract materials!).
   - **Grand Citadel & Bridge Kit (`game/province/assets/models/`):** `citadel_wall.glb` (`1,387` tris), `citadel_tower.glb` (`1,942` tris), `citadel_gatehouse.glb` (`3,136` tris, open arch `5.6×4.8 m`), `citadel_keep.glb` (`6,500` tris, flying buttresses + emerald vault), `bridge_span.glb` (`3,184` tris, `0.0066 m` max deck error) — `check_citadel_kit.gd` **ALL CHECKS PASSED**, `citadel_bridge_turnaround.png` visually approved!
   - **Compounds & Landmarks Kit (`game/province/assets/models/`):** `collegium_hall.glb` (`3,168` tris), `aqueduct_bay.glb` (`1,120` tris), `aqueduct_cistern.glb` (`1,772` tris), `stilt_hut.glb` (`2,523` tris), `boardwalk_span.glb` (`884` tris), `monolith_wreck.glb` (`2,091` tris), `astral_spire.glb` (`2,565` tris) — `check_compounds_kit.gd` **ALL CHECKS PASSED**, `compounds_turnaround.png` visually approved!
   - **Biome Nature & Props Kit (`game/province/assets/models/`):** `tree_jungle_hero.glb` (`4,150` tris), `tree_jungle_med.glb` (`2,140` tris), `tree_bog_cypress.glb` (`2,482` tris), `cliff_boulder.glb` (`550` tris), `crystal_node.glb` (`530` tris), `camp_lantern.glb` (`600` tris), `camp_brazier.glb` (`892` tris) — `check_nature_kit.gd` **ALL CHECKS PASSED** (`98` PASS, `0` FAIL), `nature_kit_turnaround.png` inspected!
4. **Milestone 2A & 2B Completed Deliverables:**
   - **2A — LoL Controls, Mouse Aim, Camera & Exploration HUD (`game/province/`):** `scripts/province_camera.gd`, `scripts/province_player.gd`, `scripts/province_hud.gd`, `tests/verify_controls_hud.gd` — independently verified **`ALL OK`**, `0` engine errors/warnings! Covers 4-heading screen-aligned `WASD` (`3.4 m/s` walk / `6.8 m/s` sprint), independent mouse-aim kiting & casting from staff crystal, live `M` Click-to-Move + instant `WASD` interrupt, 8/8 sprint bridge crossings, 24,000 random sprint ticks clean, all 20 POIs + 5 Waystones walkable, `160×160` baked minimap, `F1`–`F6` POI banners, `Tab` reveal propagation.
   - **2B — 20-POI Bright Sands World & MultiMesh Scattering (`game/province/`):** `scripts/province_world.gd`, `tests/verify_world.gd` — independently verified **`ALL OK`** (`70 ok, 0 failed`, `0` engine errors/warnings): `20/20` POIs populated, `74` landmarks (`4` bridges, `5` Waystones, `4` cistern water discs + 2 Amethyst Pools), `702` MultiMesh instances + `52` pilings across `225` chunked batches, `692` solids, `10` proximity-pooled dynamic lights across `294` lamp candidates, `312,626 m²` flood-fill walkable with all 4 Citadel gates open, `145 ms` build time, `deck_height_at()` for boardwalks/pier.
   - **2C — Full Province Scene Integration & E2E Verification (`game/province/`):** `province.tscn`, `scripts/province_main.gd`, `tests/verify_province.gd`, backward-compatible `obstacle_fn`/`deck_fn` hooks in `province_player.gd`, and `game/project.godot` main scene wired to `res://province/province.tscn` (`113/113` core checks passing).
5. **Milestone 3 (Stretch) Completed Deliverables:**
   - **Patrolling Stylized 3D Skeleton Guards (`scripts/province_skeletons.gd`):** 8 rigged `skeleton_stylized.glb` guards placed across `gnarled_jungle` (2 staggered sentries), `grand_citadel` (2 courtyard guards), `fallen_monolith` (1), `arcane_collegium` (1), `blightmire` (1), and `waterfall_sanctum` (1); 15 fps stepped `Idle`/`Walk`/`Attack`/`Collapse`, patrol → chase (`14 m`) → `300 ms` telegraph → attack, 2-hit *Ghosts 'n Goblins* `Collapse` + `8 s` respawn on `StaffBolt` impact, chunk streaming, `Tab` Reveal compatible, `0` extra `OmniLight3D`s.
   - **Seamless `650 ms` ISO ↔ First-Person Legendary Treeline (`scripts/province_fp_rig.gd`):** Grounded Split-Crown Root Arch at `gnarled_jungle` (`(-164, -162)`), `14 m` enter / `19 m` exit hysteresis (+ manual `P` toggle anywhere), 3-stage `650 ms` camera handoff (`FOV 88° → 76°`), royal-violet scalloped hat brim (`<= 5.9%` worst motion, center `<= 2.3%`) + gnarled plum-wood & cyan-crystal staff viewmodel (`x >= 77%`, `y >= 60.4%`, `0` vertices in center combat lane across 16:9 / 1280×1024 / 2560×1080), `Tab` Reveal emerald trace up the staff shaft, and clean FP movement/aim/bolt casting (`verify_province.gd`: **`179 ok, 0 fail`**, `0` engine errors/warnings; `game/province/` total footprint **`8.23 MB`**).
6. **Architecture, Roadmap & Art Direction Docs:**
   - `docs/lookdev_v2/SOL_CONCEPT_DIRECTION.md` & `docs/lookdev_v2/PROVINCE_BIOME_CONCEPTS.md` (`gpt-6.2-sol` High)
   - `docs/PROVINCE_ARCHITECTURE.md`, `docs/ROADMAP.md`, `docs/LOOKDEV_V2_BRIEF.md`, `prompts/OVERARCHING_GOAL_PROMPT.md`

---

- **Completed Phase 2 Deliverables (so far):**
  - **Baseline 1080p Vulkan GPU Captures:** `game/province/tools/capture_beauty_slice.gd` + `game/province/tools/captures/baseline/` (`contact_color.png`, `contact_grayscale.png`, 8 individual 1080p PNGs, `metrics.txt`, RTX 3070 Ti `~7 ms` median, `0` errors).
  - **Minimalistic Nature Ambience (`province_ambience.gd` + `verify_ambience.gd`, `gpt-6.3-astra` High):** Independently verified `ALL OK` (`0` errors): `220` fireflies (`180` West Bank + `40` spawn), `75` twilight moths, `90` falling violet canopy petals, `55` low bog/river mist wisps (`0.14–0.44 m`), `3` in-memory procedural WAV audio loops (`12.3 ms` audio bake, `-5 dB` FP ducking), `77 us` avg tick, `0` extra lights.
  - **Stylized 3D Hooded Root-Goblin (`root_goblin.glb`, `gpt-6.3-astra` High):** Independently verified `RESULT: PASS` (`check_root_goblin.gd`, `0` errors; `root_goblin_turnaround.png` visually approved!): `7,676` tris (`GoblinBody`, `GoblinGlow`, `GoblinRelic`), `13` bones, `0` unweighted verts, `4 × 512²` embedded painterly PBR maps, `4` stepped 26-track clips (`Idle`, `StumpCrouch` `0.67 m`, `Rummage`, `ScurryFlee` clutching stolen amethyst relic), `0.000 m` ground contact.
  - **9-Piece West Bank Micro-Foliage, Ruins, Outpost & Chest Kit (`game/province/assets/models/`, `gpt-6.3-astra` High):** Independently verified `RESULT: ALL CHECKS PASSED` (`check_west_dressing_kit.gd`, `0` errors; `west_dressing_turnaround.png` visually approved!): `fern_clump`, `bog_reeds`, `shroom_cluster`, `gnarled_root`, `ruin_wall`, `outpost_shack`, `timber_fence`, `roadside_shrine`, `loot_chest` (`8,768` tris combined, `788 KB`, zero embedded textures, exact `PM_*` shared materials).
  - **Hooded Root-Goblin Scavenger AI (`province_goblins.gd` + `verify_goblins.gd`, `gpt-6.3-astra` High):** Independently verified `ALL OK` (`0.066 ms/tick`, `0` errors): 6 West Bank goblins paired with chests (`StumpCrouch` ↔ `Rummage` → `ScurryFlee` clutching glowing relic + 3-mote glint trail, bolt hit + burrow respawn).
  - **West Bank Cozy-Pocket Dressing, Twilight Shader & A/B GPU Proof (`province_world.gd`, `province_terrain.gdshader`, `province_camera.gd`, `province_main.gd`):** Added 7 outpost shacks, 9 roadside shrines, 18 ruin walls, 23 fences, 6 chests, 280 ferns, 160 reeds, 120 glowing mushroom clusters, 80 gnarled roots (`1,342` lush / `1,022` clean instances), darkened mossy 4–6 m twilight lanes, `F3` canopy clearance, and contextual `13.8 m` cozy diorama framing inside West Bank pockets (`18.0 m` on bridges/vistas). Locked A/B winner **`cozy_lush`** after RTX 3070 Ti `1920×1080` Vulkan comparison (`6.9–7.0 ms` median, `0` errors across all 6 test suites + `--quit-after 30`; `floppy.exe` untouched at `91,648` B).

## In-Flight Background Tasks
- None. `game/cozy_lab/cozy_lab.tscn` is complete, verified headlessly and on Vulkan RTX 3070 Ti (`matrix_3x3.png`), and ready for user interactive playtesting. Audio licensing & ElevenLabs/local scratch decision awaiting user pick.

---

## Next Atomic Queue (Map-First Priority Order)
1. **Milestone 0 Closeout:** Inspect `skeleton_stylized_turnaround.png` and `waystone_turnaround.png` via `read_file`; independently run `check_skeleton_v2.gd`, `check_waystone_v2.gd`, `verify_diorama.gd`, and `tools/size.ps1`; write `docs/LOOKDEV_V2_BRIEF.md`; update `DEV_STATE.md`.
2. **Milestone 1A (Terrain & River Skeleton):** Build `game/province/` `640 m × 640 m` Bright Sands–layout chunked heightfield terrain (`10×10` `64 m` streamable chunks with `StaticBody3D` collision), central NW→SE Cobalt River + waterfalls + Central Lake + Southern Lagoon, biome ground shader (with `Tab` Circuit Reveal), and verified road/ramp connectivity across all 5 quadrants.
3. **Milestone 1B (Modular Stylized-3D Blender Kits):** Build & visually inspect Cycles turnarounds of modular painterly `512×512` `.glb` kits (`game/province/assets/models/`): Grand Citadel kit (curtain walls, towers, gatehouse, central keep), Compound/Ruins kit (Collegium hall, Aqueduct arch/cistern, Stilt-Coven bog hut & boardwalk, Fallen Monolith hull shards, Astral Signal Spire, arched lantern stone bridge), and Biome Nature kit (stylized violet jungle trees, bog cypress, amethyst cliff/boulders, glowing crystal clusters, camp lanterns/braziers).
4. **Milestone 2 (Populate Full Bright Sands–Layout Map + Controls + HUD):** Place every named POI across Center / NW / NE / SW / SE + 5 `waystone_gateway.glb` extraction arches via data-driven `province_data.gd`, `MultiMeshInstance3D` instancing, and proximity-pooled lantern lights; wire LoL-style `WASD` + Mouse Aim (+ `M` Click-to-Move, `Shift` sprint), native 1080p (`F11`/`V`), POI Zone Banner + Corner Minimap + `F1`–`F6` quadrant jump shortcuts, and full `verify_province.gd` headless verification!
5. **Milestone 3 (Stretch Tonight Only After Full Map Is 100% Solid):** Place patrolling `skeleton_stylized.glb` guards at key ruins/citadel/jungle and prototype the seamless Isometric ↔ First-Person Legendary Treeline threshold transition.
