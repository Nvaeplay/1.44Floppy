# 1.44 Floppy — Phase 6 Comprehensive A/B Visual Asset Comparisons & Default Selections

> **Art & Visual Development Lead:** GPT-6.3 Astra (`codex / gpt-6.3-astra`, 7 specialized art workstreams `A1`–`A7`).
> **Asset Retention Policy:** All **Version A** assets are preserved **100% untouched** and repurposed for entry-level progression tiers, common frontier variants, and live in-game `[U]` Version A ↔ Version B comparison. Zero assets were deleted or overwritten.

---

## Executive Summary of Recommendations

| Priority | Category | Plate | Version B Assets (`models_v2/` & `icons/`) | Recommended Default / Tier Strategy |
|---:|---|---|---|---|
| **1** | **Wizard & 3 Goblin Archetypes** | [ab_01_wizard_and_goblins.png](phase6_ab/ab_01_wizard_and_goblins.png) | `wizard_v2.glb` (`7,303` tris), `goblin_scavenger_v2.glb` (`7,532`), `goblin_thief_v2.glb` (`7,130`), `goblin_aggressive_v2.glb` (`7,784`) | **Version B default** (exact rigs & animation clips preserved, unmistakable silhouette read across all 3 goblin archetypes; Version A kept for `[U]` A/B toggle & retro mode) |
| **2** | **Guards, Oracles & Sanctuary Workshops** | [ab_02_guards_oracles_sanctuary.png](phase6_ab/ab_02_guards_oracles_sanctuary.png) | `oracle_warden_v2.glb` (`3,906`), `oracle_scholar_v2.glb` (`4,632`), `sanctuary_tailor_stall.glb` (`5,328`), `sanctuary_alchemy_cauldron.glb` (`4,380`), `sanctuary_spell_lectern.glb` (`3,462`) | **Version B default** (enormous craft jump on fluted Warden armor, star-chart Oracle robes & cozy Sanctuary hub stations; Version A preserved for `[U]` toggle) |
| **3** | **Mountainside-Integrated Castle Redesign** | [ab_06_mountainside_castle.png](phase6_ab/ab_06_mountainside_castle.png) | `castle_mountain_envelope_v2.glb` (`13,833`), `castle_rock_interior_v2.glb` (`6,716`), `castle_cliff_turret_v2.glb` (`2,558`), `castle_balcony_overhang_v2.glb` (`1,824`) | **Version B default** (restores `v0.4` mountainside-carved Gothic silhouette, stepped watchtowers up to 22 m, amethyst cliff outcrops & exposed living-rock interiors across all 3 floors!) |
| **4** | **Castle Interiors & Ornate Furnishings** | [ab_03_castle_interiors.png](phase6_ab/ab_03_castle_interiors.png) | `castle_chandelier_v2.glb`, `castle_bookshelf_v2.glb`, `castle_scrying_orb_v2.glb`, `castle_banner_v2.glb`, `castle_reliquary_chest_v2.glb` (`17,141` tris total) | **Version B default** inside Oracle's Bastion; **Tier Repurpose:** wooden Version A `loot_chest.glb` for common/outer chests, ornate `castle_reliquary_chest_v2.glb` for Floor 2–3 Oracle Vault chests! |
| **5** | **Flora, Crystals, Burrow & Explorer Backpack** | [ab_04_env_forage_burrow.png](phase6_ab/ab_04_env_forage_burrow.png) | `forage_mushroom_v2.glb` (`1,265`), `forage_herb_flower_v2.glb` (`1,208`), `forage_berry_bush_v2.glb` (`1,460`), `crystal_formation_v2.glb` (`994`), `goblin_burrow_v2.glb` (`2,696`), `backpack_v2.glb` (`1,688`) | **Version B + Tier Repurpose:** Version A backpack serves **Tier 0–1 starter satchels**; `backpack_v2.glb` serves **Tier 2–3 upgraded Explorer/Master packs**! Version B flora, crystals & Goblin Burrow dens active by default! |
| **6** | **World Landmarks** | [ab_05_world_landmarks.png](phase6_ab/ab_05_world_landmarks.png) | `tree_hero_v2.glb` (`5,878`), `waystone_gateway_v2.glb` (`6,388`), `camp_lantern_v2.glb` (`1,002`), `outpost_shack_v2.glb` (`4,092`), `ruin_arch_v2.glb` (`2,768`) | **Blended Retention:** Keep **Waystone A** (swirling portal) in Sunken Cove + **Waystone B** (ASCII rune arch) in Starlit Moor; blend **Trees A & B** for rich forest variety; **Version B** for cottages, shepherd lanterns & ivy ruin arches! |
| **7** | **Painted Item, Element & Spell Icons** | [ab_07_item_icons.png](phase6_ab/ab_07_item_icons.png) | **44** `128×128` RGBA transparent PNGs in `game/cozy_lab/assets/icons/` (all 37 items + 6 spells + Safe Pocket) | **Version B default** inside `Tab` Satchel & Sanctuary Hub UI; original 2-letter geometric badges retained cleanly as Version A fallback (`[U]` toggle)! |

---

## Detailed Workstream Notes
- **Plate 01 — Wizard & 3 Goblins:** [ab_01_notes.md](phase6_ab/ab_01_notes.md) · [ab_01_wizard_and_goblins.png](phase6_ab/ab_01_wizard_and_goblins.png)
- **Plate 02 — Guards, Oracles & Sanctuary Workshops:** [ab_02_notes.md](phase6_ab/ab_02_notes.md) · [ab_02_guards_oracles_sanctuary.png](phase6_ab/ab_02_guards_oracles_sanctuary.png)
- **Plate 03 — Castle Interiors & Furnishings:** [ab_03_notes.md](phase6_ab/ab_03_notes.md) · [ab_03_castle_interiors.png](phase6_ab/ab_03_castle_interiors.png)
- **Plate 04 — Flora, Crystals, Burrow & Backpack:** [ab_04_notes.md](phase6_ab/ab_04_notes.md) · [ab_04_env_forage_burrow.png](phase6_ab/ab_04_env_forage_burrow.png)
- **Plate 05 — World Landmarks:** [ab_05_notes.md](phase6_ab/ab_05_notes.md) · [ab_05_world_landmarks.png](phase6_ab/ab_05_world_landmarks.png)
- **Plate 06 — Mountainside-Integrated Oracle's Bastion:** [ab_06_notes.md](phase6_ab/ab_06_notes.md) · [ab_06_mountainside_castle.png](phase6_ab/ab_06_mountainside_castle.png)
- **Plate 07 — 44 Painted Dark-Fantasy Icons:** [ab_07_notes.md](phase6_ab/ab_07_notes.md) · [ab_07_item_icons.png](phase6_ab/ab_07_item_icons.png)

## Technical Compliance Summary (Verified in Godot 4.7.2 Headless)
- **Total Version B 3D Models:** `29` `.glb` assets (`0` Godot load errors, `0` dynamic lights embedded, `0` unweighted rig vertices, all ground pivots at `Y = 0` or exact wall/ceiling mount points).
- **Total Painted UI Icons:** `44` `128×128` RGBA transparent PNGs (`0` baked text, verified readable at 48 px).
- **In-Game Comparison:** Press **`U`** anytime (or click **`Art [U]`** inside the `Tab` overlay) to switch live between **Version A** (original assets) and **Version B** (Astra 6.3 refined assets) without reloading the scene!
