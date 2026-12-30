# Phase 8 Locked Design Decisions (`1.44 Floppy` — Bright Sands–Scale Cozy Moonlit Basin)

> **Locked via `/grill-me` interview (2026-12-30).** Authoritative implementation contract for Phase 8 (`feat/phase8-world-assets-expansion`).

1. **1.44 MB Scope:** Full-scale Godot PC game — `1.44 MB` is in-world lore & aesthetic theme only. Keep `build/floppy.exe` (`91,648` B) untouched as the original jam artifact.
2. **Sanctuary Hub & Co-op Spawns:** Sanctuary stays **seamless inside the `1,600 m × 1,600 m` raid world** (central Hearthlight safe haven matching `docs/phase8_bright_sands_scale/map_1600m_topographic.png`). All co-op wizards spawn together at Sanctuary's Compass Hearth.
3. **Single Canonical `1,600 m` Geography:** Align `game/cozy_lab/world_v8/world_v8_layout.gd` (Map 2) to **Map 1's cartography** (`01_COZY_BASIN_1600M_CARTOGRAPHY.md` — 16 hubs, 6 Waystones, meandering rivers, lantern roads) so Map 3's `world_v8_poi_recipes.gd` fits 1:1 on dry walkable terrain.
4. **Encumbrance Tension:** Apply a **`-15%` movement speed penalty above 80% carried satchel weight** (clear HUD encumbrance indicator + extraction tension without feeling sluggish).
5. **Ring 3 ("Farnight") Lanterns:** Farnight roadside lamps **start unlit** and can be **ignited by wizards during a raid** (interact/spell). They reset per expedition by default, and **unlock permanent lighting** once that Ring 3 region's landmark is purified.
6. **Horizon Beacons:** Elevate and scale up the 6 distant horizon beacons (`Windmill Ridge`, `Lunar Arch`, `Observatory Dome`, `Harbor Light`, `Sector-Zero Monolith`, `Crown Watch`) to match Map 1's beacon heights so silhouettes guide navigation across `1,600 m`.
7. **Story & Lore Canon:**
   - **Sector-Zero:** Locked to the NE Rift `(622, -612)` (with minor reality leaks at Moonfall Ruins & Sanctuary's Compass Hearth).
   - **The Hacker Man:** The `3.2 m` Sector-Zero Avatar is an outer construct shell around a wizard-sized core; his motive is morally gray (an archivist attempting to salvage/migrate a failing disk).
   - **Naming:** Standardize on **"Raider Goblin"** (matching live code) and `GAME_DESIGN_SPEC.md` backpack tier names (`Arcane Explorer's Pack`, `Master Relic Satchel`).
   - **Open Mysteries:** Leave Story Volume 2's 5 mysteries (*Wren, inward Vault wards, 7th chair, King Rattlebag's sack, new star*) intentionally unresolved for Acts II–III player discovery.
8. **Scene Rollout:** Keep Phase 7 `cozy_lab.tscn` (+ all 15 passing automated suites) intact as a preserved slice; build the new **`1,600 m` Cozy Moonlit Basin (`world_v8_main.tscn`)** as the primary playable `project.godot` scene with full Phase 7 HUD, 6 spells, Safe Pocket, Waystone extraction, 3-floor Mountainside Citadel, and ElevenLabs Wave 2 audio.
9. **Creature Animation:** Animate new `models_v4_pack` creatures, bosses, companions & wildlife **procedurally via their named Godot pivot nodes** (fast, lightweight; full skeletal rigging deferred unless specifically requested later).
10. **Phase 7 Bug Fixes & Git Branching:** Cut `feat/phase8-world-assets-expansion` from `feat/phase7-citadel-sanctuary-redesign`; fix `thief_tug` HUD warning in `cozy_main.gd`, raise Skeleton (`0.50 s`) & Raider (`0.44 s`) melee telegraphs to `>= 0.60 s` (updating `verify_cozy_art_hud.gd` accordingly), and align `cozy_economy.gd` backpack tier names to `GAME_DESIGN_SPEC.md`.
