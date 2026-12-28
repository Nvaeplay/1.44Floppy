/goal Build and iteratively polish a **fully functional, walkable, Bright Sands–layout dark-fantasy province map** (`game/province/province.tscn`) for *1.44 Floppy: Three Wizards vs. the Hacker Man* at `K:\Data\Code\Projects\1.44Floppy` by midnight tonight, following `docs/ROADMAP.md`, `docs/DEV_STATE.md`, and `docs/lookdev_v2/SOL_CONCEPT_DIRECTION.md`.

## Primary Midnight Objective: A Fully Functional Bright Sands–Layout Dark-Fantasy Map
Prioritize delivering a complete, immersive, explorable **stylized painterly 3D dark-fantasy province** (`~640 m × 640 m`, ~3–4 minutes corner-to-corner traversal matching *Bright Sands*' scale and flow) dressed with our newer stylized-3D assets, ready to launch and explore immediately on GPU when I wake up:

1. **Milestone 0 — Close Out Look-Dev v2 (First):**
   - Finish inspecting and headlessly verifying the in-flight `skeleton_stylized.glb` and `waystone_gateway.glb`, write `docs/LOOKDEV_V2_BRIEF.md`, and update `docs/DEV_STATE.md`.
2. **Milestone 1 — Bright Sands–Layout Terrain, River & Modular Stylized-3D Asset Kits (`game/province/`):**
   - Build a `640 m × 640 m` dark-fantasy province architected in streamable `64 m` terrain chunks (`10×10` grid) with real Godot `StaticBody3D` collision, winding **central NW→SE Cobalt River** + tiered waterfalls + Central Lake + Southern Cobalt Lagoon, and continuous walkable roads/ramps connecting all quadrants.
   - Sculpt modular stylized painterly 3D Blender `.glb` kits (`512×512` shared textures, inspected via Cycles turnaround renders before integration):
     - **Grand Citadel Kit (Center — *Base Camp*):** outer curtain walls, corner towers, 4 cardinal gatehouses, central multi-spire Gothic keep with glowing amber windows & hidden emerald-circuit vault.
     - **Compound & Landmark Kit:** Arcane Collegium hall (*Science Campus*), Aqueduct arches & cisterns (*Water Facility*), Stilt-Coven bog huts & raised wooden boardwalks (*Swamp Camp*), Fallen Obsidian Monolith hull shards (*Crashed Ship* — ancient tech exposed on `Tab` Reveal!), Astral Signal Spire (*Comms Tower*), arched lantern stone bridges.
     - **Biome Nature Kit:** Gnarled violet jungle trees (2 variants), Blightmire twisted bog cypress, amethyst rock/cliff outcrops, faceted ice-cyan crystal clusters, glowing amber lanterns/braziers.
3. **Milestone 2 — Populate Every Bright Sands–Inspired Quadrant, Controls & Exploration HUD:**
   - Populate all 5 quadrants cleanly via data-driven `province_data.gd` with `MultiMeshInstance3D` instancing and proximity-pooled dynamic lights (smooth 60+ fps at **1080p**):
     - **Center:** Grand Dark-Fantasy Citadel, Crystal Quarry (*Dig Site*), North Relay Obelisk (*North Uplink*)
     - **NW (Extreme Tier):** Gnarled Violet Jungle, Thornhold Camp (*Jungle Camp*), Fallen Obsidian Monolith Wreck (*Crashed Ship*)
     - **N/NE (Low–Mid Tier):** Waterfall Sanctum (*Waterfall Labs*), Plumwood Camp (*Woodcutter*), Astral Signal Spire (*Comms Tower*), Amethyst Rock Pools
     - **SW (Moderate Tier):** Blightmire Swamp, Stilt-Coven Boardwalk Camp (*Swamp Camp*), Sunken Crystal Mine (*Abandoned Mine*), West Tithe Depot
     - **S/SE (High-Traffic Compounds):** Arcane Collegium (*Science Campus*), Aqueduct Cisterns (*Water Facility*), Alchemist Vault (*Vaccine Labs*), Leyline Forge (*Power Plant*), Cobalt Lagoon & South Relay Obelisk
     - **Extraction Landmarks:** 5 **Ancient Waystone Extraction Gateways** (`waystone_gateway.glb`) around key overlooks & riverbanks
   - **Controls & HUD:** Modern **LoL-style `WASD` movement + independent mouse aiming** (ground reticle, Left Click / `Z` / `Space` casts cyan bolt, `Shift` sprint), live **`M` toggle for classic Left-Click-to-Move** (`Right Click` / `Z` / `Space` casts), **`Q`/`E` camera rotate**, **`1`/`2`/`3` zoom**, **native 1080p (`F11` fullscreen + `V` resolution toggle)**, live **`Tab` Circuit Reveal**, **POI Zone & Threat-Tier Banner**, **Corner Minimap**, and **`F1`–`F6` quadrant quick-warp keys** so I can inspect every biome immediately.
4. **Milestone 3 — Stretch Polish (ONLY After the Full Map Passes 100% Verification):**
   - Place ambient patrolling `skeleton_stylized.glb` warriors in key ruins/citadel/jungle and prototype the seamless `650 ms` Isometric ↔ First-Person transition (purple hat brim + raised crystal staff per `SOL_CONCEPT_DIRECTION.md`) at the Legendary Jungle Treeline arch.

## Model Routing & Quota Continuity Rules (Strict)
- **Core Concepts, Art Direction & Concept Plates:** `codex` / `gpt-6.2-sol` (`options: {"reasoningEffort": "high"}`).
- **Primary Blender Sculpting & Godot Implementation:** `claudeAgent` / `claude-opus-5-6` (`options: {"effort": "high"}`), up to 3 parallel disjoint workers.
- **Quota Fallback Tier 1 (if `claude-opus-5-6` hits usage limits):** Switch implementation cleanly to **`antigravity` / `claude-opus-5-5`** (Google account) if available; log the switch in `docs/DEV_STATE.md`.
- **Quota Fallback Tier 2 (if both Claude accounts hit limits):** Pivot cleanly to **`codex` / `gpt-6.2-sol` (`high`)** and **`codex` / `gpt-6.3-astra` (`high`)** to continue brainstorming mechanics, generating concept art (3-wizard trio specializations, remaining biomes/scavengers), experimenting with assets, and refining documentation while scheduling a periodic check (`schedule`, every 45–60 min) to resume Claude once its usage resets.
- **Zero-Lost-Context Ledger:** Update `docs/DEV_STATE.md` after every completed wave or model switch so transitioning between models never loses context or duplicates work.

## Hard Constraints & Verification Gates
- **Never overwrite preserved baselines:** Keep `build/floppy.exe` (`91,648` B via `tools/size.ps1`), `src/`, `tools/`, `game/diorama/` (`165/165` art benchmark), `game/diorama/blender_spike/`, `game/scenes/`, and `game/rig_bench/` untouched. Keep `game/diorama/diorama.tscn` runnable; only point `project.godot` main scene to `res://province/province.tscn` once `verify_province.gd` passes 100% cleanly.
- **Storage discipline:** Shared texture library & modular instanced `.glb` kits disciplined for the `20–22 GB` install target (`30 GB` cap).
- **No GUI / Desktop Control / Premature Git:** Never launch interactive GUI windows or control the desktop. Do NOT run `git init` or push to GitHub until I wake up and review the base build.
- **Rigorous Verification:** Inspect every new Blender asset's Cycles turnaround via `read_file`; run `verify_province.gd` (all chunks/collision/POIs/bridges/controls/minimap/reveal/light & triangle budgets, `0` engine errors/warnings), `--quit-after 30`, `verify_diorama.gd`, and `tools/size.ps1`. Leave Cycles previews, exact launch command, and an honest summary of every model used and what awaits my GPU eyes.
