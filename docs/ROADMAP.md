# 1.44 Floppy: Three Wizards vs. the Hacker Man — Development Roadmap

> **Project Root:** `K:\Data\Code\Projects\1.44Floppy`  
> **Engine & Art Pipeline:** Godot 4.7.2 (`Forward Plus`, native 1080p-ready) + Blender 4.5.18 LTS headless (`bpy` → `.glb`)  
> **Storage Target:** `20–22 GB` total install size (`30 GB` hard ceiling) across maps, assets, audio, gear, and future expansions  
> **Preserved Baselines (Never Overwrite):**
> - Original Win32 C jam build: `build/floppy.exe` (`91,648` bytes via `tools/size.ps1`)
> - Locked pixel-3D artistic reference benchmark: `game/diorama/` (`165/165` headless checks passing)
> - Blender spike archive: `game/diorama/blender_spike/`

---

## 1. Core Creative & Technical Pillars

1. **Immediate Target (Tonight Before Midnight): A Fully Functional Bright Sands–Layout Dark-Fantasy Map (`game/province/`):**
   - Full-scale playable **original dark-fantasy province** (`~640 m × 640 m`, ~3–4 minutes corner-to-corner traversal matching *Bright Sands*' iconic rhythm!) built with **streamable `64 m` terrain chunks**, real Godot **`StaticBody3D` collision**, **`MultiMeshInstance3D` instancing**, shared `512×512` painterly stylized-3D textures, and proximity-pooled dynamic lights.
   - **Complete Bright Sands–inspired Geography & Named POIs (Dark-Fantasy Interpretation):**
     - **Central Waterway:** Winding **Cobalt River** (NW → Center → SE) with tiered waterfalls, central lake, southern Cobalt Lagoon, and **arched lantern stone bridges** connecting West and East banks.
     - **Center (Contested Hub):** **Grand Dark-Fantasy Citadel** (*Base Camp* — outer curtain walls, 4 cardinal gatehouses, inner courtyard, central Gothic spire keep, burning amber windows, hidden circuit vault), flanked by **Crystal Quarry** (*Dig Site*) & **North Relay Obelisk** (*North Uplink*).
     - **Northwest (Extreme Tier):** **Gnarled Violet Jungle** + **Thornhold Camp** (*Jungle Camp*) + **Fallen Obsidian Monolith Wreck** (*Crashed Ship* — exposes buried ancient-tech superstructure on `Tab` Reveal!).
     - **North / Northeast (Low–Mid Tier):** **Waterfall Sanctum** (*Waterfall Labs*), **Plumwood Camp** (*Woodcutter Camp*), **Astral Signal Spire** (*Comms Tower*), **Amethyst Rock Pools & East Caverns**.
     - **Southwest (Moderate Tier):** **Blightmire Swamp** + **Stilt-Coven Camp** (*Swamp Camp*, elevated timber boardwalks & stilt huts) + **Sunken Crystal Mine** (*Abandoned Mine*) + **West Tithe Depot**.
     - **South / Southeast (High-Traffic Compounds):** **Arcane Collegium** (*Science Campus*), **Aqueduct Cisterns** (*Water Facility*), **Alchemist Vault** (*Vaccine Labs*), **Leyline Forge** (*Power Plant*), **Cobalt Lagoon & South Relay Obelisk**.
     - **Extraction Landmarks:** **5 Ancient Waystone Extraction Gateways** (`waystone_gateway.glb`) positioned around key riverbanks & perimeter overlooks.
2. **Intermediate Stylized Painterly 3D Aesthetic (Look-Dev v2):**
   - Halfway between chunky pixel art and high-detail 3D (*The Cycle: Frontier* / *Wayfinder* / *Sea of Thieves* stylized PBR fidelity in dark fantasy): midnight indigo `#120A2E`, amethyst stone `#543987`, plum bark `#4D2442`, violet-magenta canopy `#9E29E8` / `#EE8BFF`, cobalt water `#1448E8`, ice-cyan glow `#24C8FF`, amber lanterns `#FFC828` / `#F27410`, phosphor-emerald buried circuits `#22B86B` / `#68FFAE`, crimson threat `#FF1838`.
3. **Controls & Dual-Camera Vision:**
   - **Province Exploration (Isometric, Tonight):** Modern **LoL-style `WASD` movement + independent mouse cursor aiming** (ground aim reticle, Left Click / `Z` / `Space` casts toward cursor, `Shift` sprint), plus live **`M` toggle for classic Left-Click-to-Move** (`Right Click` / `Z` / `Space` casts), **`Q`/`E` rotate**, **`1`/`2`/`3` zoom**, **POI Zone Banner + Corner Minimap**, **1080p native (`F11` fullscreen + `V` resolution toggle)**, and live **`Tab` Circuit Reveal**.
   - **High-Danger Legendary Zones (First-Person Immersion):** Seamless `650 ms` transition into first-person staff combat with scalloped royal-violet wizard hat brim framing top 2–5% and raised cyan crystal staff (per `docs/lookdev_v2/SOL_CONCEPT_DIRECTION.md`).
4. **Dual-Mode Universe (Multiplayer Trio Extraction Primary + Separate Single-Player Story Mode):**
   - Both modes share the exact same world, stylized 3D kit, folklore loot (`Common` → `Legendary`: cloaks, staves, spellbooks, scrolls, relics), visible tiered medieval cloth/leather satchels, *Ghosts 'n Goblins* skeletons, loot-seeking scavengers, Waystone extraction rituals, and Corruption Storm.

---

## 2. Model Routing & Quota Continuity Protocol

| Role | Primary Model | Fallback Tier 1 (Claude Quota Hit) | Fallback Tier 2 (All Claude Quota Exhausted) |
|---|---|---|---|
| **Orchestration, Verification & State Ledger** | Gemini Neon (`high`) | Gemini Neon (`high`) | Gemini Neon (`high`) |
| **Core Concepts, Art Direction & Concept Plates** | `codex` / `gpt-6.2-sol` (`reasoningEffort: "high"`) | `codex` / `gpt-6.2-sol` (`high`) | `codex` / `gpt-6.2-sol` (`high`) |
| **Blender Sculpting & Godot Implementation** | `claudeAgent` / `claude-opus-5-6` (`effort: "high"`) | `antigravity` / `claude-opus-5-5` (Google account) | Pivot to `codex` (`gpt-6.2-sol` `high` & `gpt-6.3-astra` `high`) for concept art, mechanic design, asset experiments & docs while scheduling a periodic check (`schedule`, 45–60 min) to resume Claude once usage resets |

### Continuity Rules
- Update **`docs/DEV_STATE.md`** immediately after every wave or model transition (completed files, exact test results, active quota status, next atomic step) so zero context is lost and no work is duplicated.
- Keep parallel builders strictly disjoint (max 3 concurrent). Never launch GUI windows or run `git init`/push until the user wakes up and approves publishing.

---

## 3. Prioritized Milestones (Map-First Tonight!)

### Milestone 0 — Close Out Look-Dev v2 *(Priority 1 · In Progress Now)*
- Inspect & headlessly verify `skeleton_stylized.glb` and `waystone_gateway.glb`; write `docs/LOOKDEV_V2_BRIEF.md`; update `docs/DEV_STATE.md`.

### Milestone 1 — Province Terrain, River, Biome Map & Modular Stylized-3D Kit *(Priority 2 · Tonight)*
- **1A. Province World Blueprint & Chunked Terrain Engine (`game/province/`):**
  - Build a `640 m × 640 m` **Bright Sands–layout dark-fantasy heightfield & biome map** partitioned into streamable `64 m` terrain chunks (`10×10` grid) with real Godot `StaticBody3D` collision, continuous walkable roads/ramps connecting every quadrant, central NW→SE **Cobalt River** + waterfalls + Central Lake + Southern Lagoon, and biome ground blending (amethyst highlands, mossy cobble roads, Blightmire bog, violet jungle floor).
- **1B. Modular Stylized-3D Blender Architecture & Biome Prop Kits (`game/province/assets/models/`, shared `512×512` painterly textures):**
  - **Grand Citadel Kit:** curtain wall segment, corner bastion tower, cardinal gatehouse arch, central Gothic multi-spire keep (elevated painterly 3D upgrade).
  - **Compound & Ruins Kit:** Arcane Collegium Gothic hall, Aqueduct stone arch/cistern tank, Stilt-Coven bog hut & boardwalk deck, Fallen Obsidian Monolith hull shards (with `Tab` emerald circuit seams), Astral Signal Spire tower, weathered stone lantern bridge.
  - **Nature & Biome Kit:** Stylized painterly gnarled violet jungle trees (2 variants), Blightmire twisted bog cypress, amethyst cliff/boulder formations, faceted crystal clusters, glowing amber camp lanterns/braziers.
  - Render Blender Cycles contact sheets for every modular kit and inspect visually via `read_file`!

### Milestone 2 — Populate All Bright Sands–Layout POIs, Controls, Minimap & 1080p Polish *(Priority 3 · Tonight)*
- Populate all 5 quadrants of `game/province/province.tscn` from a clean data-driven POI registry (`province_data.gd`):
  - **Center:** Grand Citadel (4 gatehouses + courtyard + keep), Crystal Quarry, North Relay Obelisk
  - **NW:** Gnarled Violet Jungle, Thornhold Camp, Fallen Obsidian Monolith Wreck
  - **N/NE:** Waterfall Sanctum, Plumwood Camp, Astral Signal Spire, Amethyst Rock Pools
  - **SW:** Blightmire Swamp, Stilt-Coven Boardwalk Camp, Sunken Crystal Mine, West Tithe Depot
  - **S/SE:** Arcane Collegium, Aqueduct Cisterns, Alchemist Vault, Leyline Forge, Cobalt Lagoon, South Relay Obelisk
  - **Perimeter/Riverbanks:** 5 Ancient Waystone Extraction Gateways (`waystone_gateway.glb`)
  - **`MultiMeshInstance3D`** forest/boulder/flora/crystal instancing + **proximity-pooled lantern/torch lights** so frame rate stays high at **1080p**!
- **Playable Exploration Controls & HUD:**
  - **LoL-style `WASD` movement + independent mouse cursor aim** (ground reticle, Left Click/`Z`/`Space` casts cyan staff bolt, `Shift` sprint) + **`M` toggle for Left-Click-to-Move** (`Right Click`/`Z`/`Space` casts).
  - **`Q`/`E` camera rotate, `1`/`2`/`3` zoom, `F11` fullscreen, `V` resolution preset (`1080p`/`960×540`/`640×360`/`480×270`), `Tab` Circuit Reveal** (lighting up emerald buried circuits across the Citadel, Monolith Wreck, and Waystones!).
  - **Diegetic Corner Minimap + POI Zone Banner** (shows current named POI, risk tier `Common`→`Legendary`, river/bridges/Waystones, and fast-travel debug hotkeys `F1`–`F6` to jump straight to any quadrant when testing!).
- **Exit Criteria (Target by Midnight):**
  - `verify_province.gd` passes 100% headlessly: all 100 chunks valid, continuous walkable ground & collision across all quadrants/bridges/gatehouses, all POIs & 5 Waystones loaded with zero shader fallbacks, LoL WASD+Mouse & `M` Click-to-Move verified, `Tab` reveal smooth, draw/light/triangle budgets audited, `0` engine errors/warnings, `--quit-after 30` clean, `game/diorama/` (`165/165`) and `floppy.exe` (`91,648` B) untouched!

### Milestone 3 — Combat, First-Person Legendary Transition, Scavengers & Extraction Loop *(Priority 4 · Stretch Tonight If Time Remains / Next Session)*
- Drop patrolling `skeleton_stylized.glb` warriors into ruins/citadel/jungle; add seamless `650 ms` Isometric ↔ First-Person transition (hat brim + raised staff per `SOL_CONCEPT_DIRECTION.md`) at the Jungle/Vault Legendary thresholds; sculpt & wire the **Hooded Root-Goblin Scavenger**, visible medieval leather satchels, 5-tier folklore loot, Waystone extraction countdown, and Corruption Storm cycle.

### Milestone 4 — Multiplayer Trio Extraction & Separate Single-Player Story Mode *(Next Major Phase)*
- Sculpt Wizards #2 & #3 with distinct specializations; host/server-authoritative Godot `ENetMultiplayerPeer` 1–3 player trio raids; separate Single-Player Story Mode sharing the same world and core simulation.

### Milestone 5 — Audio, Polish, Public GitHub Repository & `deploy.ps1` *(Production)*
- Spatialized audio pass, build size profiling within `20–22 GB` (`30 GB` cap), clean `.gitignore` + **Git LFS** + public GitHub repo push (after user review), and standalone deployment to `%LOCALAPPDATA%\Programs\1.44Floppy\`.
