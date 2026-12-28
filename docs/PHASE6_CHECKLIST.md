# 1.44 Floppy — Phase 6 Shared Development & Art Refinement Checklist

> **Dual-Workstream Coordination Board** — Strict responsibility boundaries:
> - **GPT-6.3 Astra (`codex / gpt-6.3-astra`):** EXCLUSIVELY 3D models (Version B `.glb`s), characters, goblins, guards, oracles, mountainside-integrated Castle redesign, Castle interior furnishings, Sanctuary visual kit, environmental props, painted 128×128 icons, Cycles A/B comparison sheets, and artistic recommendations.
> - **Claude Opus 5.6 (`claudeAgent / claude-opus-5-6`):** EXCLUSIVELY Technical Architecture, Godot GDScript gameplay, Safe Pocket, Sanctuary Hub services/UI, Expanded Magic, 0-Mana Staff Butt Thrust Melee, Oracle Reputation, Fair Theft & Burrow Recovery, Sound Design, Live `[U]` A/B Switcher, Integration, Testing & QA.

- **Active Branch:** `feat/phase6-progression-loop` (branched off tagged checkpoint `v0.5-world-castle-expansion` / `bb349d3`; `main` intact at `v0.4-extraction-loop` / `4f7beb3`).
- **Preserved Baselines (Strictly Off-Limits — Verified Untouched):** `build/floppy.exe` (`91,648` B / `5.24%`), `src/`, `tools/`, `game/diorama/`, `game/province/`, `game/scenes/`, `game/rig_bench/`.
- **Version A Retention & Tier-Repurposing Rule (Standing Policy):** NEVER overwrite or delete any Version A model in `game/diorama/assets/` or `game/province/assets/`. All refined Version B assets live cleanly under **`game/cozy_lab/assets/models_v2/`** (29 `.glb`s) and **`game/cozy_lab/assets/icons/`** (44 painted `128×128` RGBA PNGs), with Blender build scripts under **`game/cozy_lab/tools/blender_v2/`** and Cycles A/B comparison sheets under **`docs/phase6_ab/`**. Version A assets are repurposed as starter/common tiers (Tier 0–1 starter satchel, common wooden chests, Waystone A) while Version B serves upgraded/elite tiers (Tier 2–3 `backpack_v2.glb`, Floor 2–3 `castle_reliquary_chest_v2.glb`, Waystone B), with live `[U]` A/B toggling across all systems.

---

## Track A — GPT-6.3 Astra Art & Visual Development (7/7 COMPLETE & GODOT-VERIFIED)

| ID | Agent | Version B Deliverables (`game/cozy_lab/assets/`) | A/B Sheet (`docs/phase6_ab/`) | Status |
|---|---|---|---|---|
| **A1** | Wizard & 3 Goblin Archetypes | `models_v2/wizard_v2.glb` (`7,303` tris), `goblin_scavenger_v2.glb` (`7,532`), `goblin_thief_v2.glb` (`7,130`), `goblin_aggressive_v2.glb` (`7,784`) — exact rigs & clips preserved | `ab_01_wizard_and_goblins.png`, `ab_01_notes.md` | **DONE & APPROVED** |
| **A2** | Guards, Oracles & Sanctuary Kit | `models_v2/oracle_warden_v2.glb` (`3,906`), `oracle_scholar_v2.glb` (`4,632`), `sanctuary_tailor_stall.glb` (`5,328`), `sanctuary_alchemy_cauldron.glb` (`4,380`), `sanctuary_spell_lectern.glb` (`3,462`) | `ab_02_guards_oracles_sanctuary.png`, `ab_02_notes.md` | **DONE & APPROVED** |
| **A3** | Castle Interiors & Furnishings | `models_v2/castle_chandelier_v2.glb`, `castle_bookshelf_v2.glb`, `castle_scrying_orb_v2.glb`, `castle_banner_v2.glb`, `castle_reliquary_chest_v2.glb` (`17,141` tris total) | `ab_03_castle_interiors.png`, `ab_03_notes.md` | **DONE & APPROVED** |
| **A4** | Env Props, Flora, Crystals, Burrow & Pack | `models_v2/forage_mushroom_v2.glb`, `forage_herb_flower_v2.glb`, `forage_berry_bush_v2.glb`, `crystal_formation_v2.glb`, `goblin_burrow_v2.glb`, `backpack_v2.glb` (`9,311` tris total) | `ab_04_env_forage_burrow.png`, `ab_04_notes.md` | **DONE & APPROVED** |
| **A5** | World Landmarks | `models_v2/tree_hero_v2.glb` (`5,878`), `waystone_gateway_v2.glb` (`6,388`), `camp_lantern_v2.glb` (`1,002`), `outpost_shack_v2.glb` (`4,092`), `ruin_arch_v2.glb` (`2,768`) | `ab_05_world_landmarks.png`, `ab_05_notes.md` | **DONE & APPROVED** |
| **A6** | Mountainside-Integrated Castle Redesign | `models_v2/castle_mountain_envelope_v2.glb` (`13,833`), `castle_rock_interior_v2.glb` (`6,716`), `castle_cliff_turret_v2.glb` (`2,558`), `castle_balcony_overhang_v2.glb` (`1,824`) | `ab_06_mountainside_castle.png`, `ab_06_notes.md` | **DONE & APPROVED** |
| **A7** | Painted Item, Element & Spell Icons (`medium`) | **44** `128×128` RGBA transparent painterly PNGs in `assets/icons/` (37 catalog items + 6 spells + Safe Pocket) | `ab_07_item_icons.png`, `ab_07_notes.md` | **DONE & APPROVED** |

---

## Track B — Claude Opus 5.6 Technical & Gameplay Development (10/10 COMPLETE & VERIFIED)

| Wave | Agent | Owned Files (`game/cozy_lab/`) | Automated Checks | Status |
|---|---|---|---|---|
| **O1A** | Safe Pocket, Economy & Profile v2 | `scripts/cozy_economy.gd`, `scripts/cozy_inventory.gd`, `tests/verify_cozy_economy.gd` | `290/290` ALL OK | **DONE** |
| **O1B** | Sanctuary Services & Oracle Reputation | `scripts/cozy_progression.gd`, `scripts/cozy_reputation.gd`, `tests/verify_cozy_progression.gd` | `195/195` ALL OK | **DONE** |
| **O1C** | Expanded Magic, Focuses & Scrolls | `scripts/cozy_vitals.gd`, `scripts/cozy_spells.gd`, `tests/verify_cozy_spells.gd` | `190/190` + `301/301` ALL OK | **DONE** |
| **O2A** | Sanctuary Hub Stations & Hub/Tab UI | `scripts/cozy_sanctuary_hub.gd`, `scripts/cozy_hub_ui.gd`, `scripts/cozy_inventory_ui.gd`, `tests/verify_cozy_ui.gd` | `375/375` ALL OK | **DONE** |
| **O2B** | Fair Theft, Burrow Stash & Stealth Guards | `scripts/cozy_creatures.gd`, `scripts/cozy_guards.gd`, `scripts/cozy_burrows.gd`, `tests/verify_cozy_goblins_archetypes.gd`, `tests/verify_cozy_castle.gd` | `409/409` + `188/188` ALL OK | **DONE** |
| **O2C** | Phase 6 Spatial Audio (`0` ElevenLabs spend) | `assets/audio/audio_manifest.json`, `scripts/cozy_audio.gd`, `tests/verify_cozy_audio.gd` | `279/279` ALL OK | **DONE** |
| **OMelee** | 0-Mana Staff Butt Thrust Melee | `scripts/cozy_melee.gd`, `tests/verify_cozy_melee.gd` | `134/134` ALL OK | **DONE** |
| **OCastle** | Mountainside Castle Integration (A6 + A3) | `scripts/cozy_castle.gd`, `tests/verify_cozy_castle.gd` | `188/188` ALL OK | **DONE** |
| **O3A** | Live A/B Art Hooks, Tiered Gear & 44 Icons | `scripts/cozy_player.gd`, `scripts/cozy_foraging.gd`, `scripts/cozy_crystals.gd`, `scripts/cozy_loot.gd`, `scripts/cozy_regions.gd`, `scripts/cozy_inventory_ui.gd`, `scripts/cozy_hub_ui.gd` | `1,111/1,111` ALL OK | **DONE** |
| **O3B** | Final Integration, `[U]` A/B Toggle & Showcase | `scripts/cozy_main.gd`, `scripts/cozy_hud.gd`, `tests/verify_cozy_lab.gd`, `tools/capture_phase6_showcase.gd` | `369/369` (`3,442` total across 15 suites) ALL OK | **DONE** |

---

## Shared Cross-Track Contracts

### Sanctuary Station World Coordinates (Moonlit Bridge & Overlook — Flat Dry Cobble Plaza `y = 0.40 m`)
- **Quartermaster & Satchel Tailor Stall:** `Vector3(11.6, 0.4, 9.2)` facing west toward plaza `(8.0, 9.2)`
- **Herbalist's Alchemy Cauldron:** `Vector3(5.4, 0.4, 11.8)` facing NE toward plaza `(8.0, 9.2)`
- **Arcane Spell Lectern:** `Vector3(8.6, 0.4, 14.6)` facing north toward plaza `(8.0, 9.2)` *(relocated from `(9.4, 6.2)` after RTX 3070 Ti visual QA caught the river ravine slope!)*
*(All three stand cleanly on dry flat `y = 0.40` cobbles, clear of the `sanctuary` warp `(10.0, 0.4, 12.0)` and bridge approach!)*

### Goblin Burrow Recovery Stash Coordinates (Near Each Thief Goblin's Territory)
- **Burrow 1 (`root_hollow`):** `Vector3(-12.5, 1.2, -13.5)`
- **Burrow 2 (`emerald_fen`):** `Vector3(34.0, 0.5, 18.0)`
- **Burrow 3 (`briar_deep`):** `Vector3(-34.5, 1.2, -18.5)`

### Keybinding Contract (Zero Conflicts)
- `U` → Live **Version A ↔ Version B Art Toggle** (in-game visual comparison of Astra 6.3 refined assets vs. Version A originals — also clickable inside `Tab` Dev panel!)
- `4` / Mouse Wheel → Cycle Unlocked Offensive/Tactical Spells (`Arcane Bolt`, `Aether Surge`, `Phase Blink`, `Aether Snare`, `Starlight Nova`)
- `5` / `Ctrl` → Cast **Arcane Aegis** Shield
- `LMB` / `Z` / `Space` → Cast Active Spell (**auto-falls back to 0-Mana Staff Butt Thrust** when out of Mana!)
- `K` / `MMB` → Dedicated **0-Mana Staff Butt Thrust** melee shove (`1` dmg + `2.4 m` knockback stagger)
- `Tab` → Satchel Inventory, **Soul-Bound Safe Pocket**, Banked Stash, Audio Mixer, Dev Audio Lab & **Art A/B Toggle**
- `Hold F` → Contextual Interact (Sanctuary Hub Stations / Burrow Recovery Stash / Loot Chest / Waystone / Crystal / Foraging / Lore & Oracles)
