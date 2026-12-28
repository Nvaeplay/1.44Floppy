# 1.44 Floppy — Dependency-Aware Development Roadmap (Phases 6–8)

> Built directly from [GAME_DESIGN_SPEC.md](file:///K:/Data/Code/Projects/1.44Floppy/docs/GAME_DESIGN_SPEC.md). Every phase builds strictly on verified, tested foundations with zero circular dependencies.

---

## Completed Foundation (Verified on NVMe `C:` & RTX 3070 Ti)
- **Phases 1–3 (`v0.3-cozy-lab-baseline`):** Core art direction, 3 live perspectives (`C`/`P`), 3 art styles (`V`), selective ASCII bleed (`G`), Macro-LOD distant horizon.
- **Phase 4 (`v0.4-extraction-loop`):** Stamina/Exhaustion, 100 Mana & 3 spells, 5-tier zero-mana Crystal Siphoning, Animated Loot Chests, Waystone Extraction, `Tab` Satchel Inventory, 5-Bus Spatial Audio + Dev Audio Lab + 26-file Wave 1 ElevenLabs Pilot (`2,249` cr used).
- **Phase 5 (`feat/phase5-world-castle-expansion`):** 4× Playable World (`88 m × 88 m`, 8 regions, `4,348 m²`, 2 Waystones), 3-Floor Explorable Castle (`Oracle's Bastion` w/ 3,143 books, ladders, helical spiral stairs, North Skybridge & East Arch exits, 6 Lore plaques, 2 Robed Oracles), 5 Neutral Guards, 43-Plant Interactive Foraging (7 species), Visible Animated 4-Tier Wizard Backpack, 3 Goblin Archetypes (Scavenger, Thief Pickpocket/Recovery, Aggressive Pack Raiders), and Phase 5 Spatial Audio (**12/12 NVMe `C:` suites = `2,353` checks, `0` errors**).

---

## Phase 6 — Complete Progression Loop, Sanctuary Hub, Oracle Reputation, New Spells & Fair Theft (Next `/goal`, 0 Audio Credit Spend)

### Dependency Graph
```text
Wave 1 (Pure Data & Core State — Parallel, Zero UI/Scene Dependencies)
  ├─ 1A: Safe Pocket + Persistent Profile v2 (`cozy_inventory.gd`, `cozy_economy.gd`)
  ├─ 1B: Sanctuary Services: Shop, Backpack Upgrades, Alchemy Crafting & Oracle Reputation (`cozy_progression.gd`, `cozy_reputation.gd`)
  └─ 1C: Expanded Spellbook (Phase Blink, Aether Snare, Starlight Nova, 3 Staff Focuses, Forbidden Scrolls) (`cozy_vitals.gd`, `cozy_spells.gd`)

Wave 2 (World Entities & Interactive Systems — Depends on Wave 1 Data Contracts)
  ├─ 2A: Physical Sanctuary Camp Stations (Tailor Stall, Herbalist Cauldron, Arcane Spell Lectern + Hub Modal UI) (`cozy_sanctuary_hub.gd`, `cozy_hub_ui.gd`)
  ├─ 2B: Thief Goblin 1.0s Telegraph, Safe Pocket Immunity & Burrow Recovery Stash + Stealth-Witnessed Oracle Guards (`cozy_creatures.gd`, `cozy_guards.gd`)
  └─ 2C: Phase 6 Procedural Audio Cues (Blink, Snare, Nova, Cauldron Brew, Tailor Upgrade, Burrow Stash — 0 ElevenLabs calls) (`audio_manifest.json`, `cozy_audio.gd`)

Wave 3 (Lead Integration, Full E2E Regression & RTX 3070 Ti GPU Proof)
  └─ Wire Sanctuary Hub, Safe Pocket UI in `Tab`, 6-Spell Hotbar/Cycle, Staff Focus Effects, Oracle Reputation Standing & Penance, Burrow Stash Loot, and 15+ Automated Test Suites on NVMe C: + 5 Live 1920x1080 Vulkan Captures!
```

### Measurable Exit Criteria (Phase 6)
- Safe Pocket (`1` slot Tier 0–1, `2` slots Tier 2–3) survives defeat while main satchel forfeits; 100% immune to Thief Goblins.
- Buying Backpack Tier 2 / Tier 3 at Sanctuary Tailor spends gold/materials, persists across reload, expands slots/weight/Safe Pocket, and visibly swaps the wizard's animated backpack on screen.
- Brewing at Herbalist's Cauldron consumes foraged plants/crystals and outputs usable upgraded potions/elixirs.
- Unlocking `Phase Blink`, `Aether Snare`, `Starlight Nova`, and Staff Focuses at the Spell Lectern works live in combat (Snare visibly roots fleeing Thief / rushing Aggressive Goblin; Blink warps cleanly respecting Castle & terrain collision; Nova pushes back ambushers).
- Unwitnessed Floor 3 Vault theft triggers zero hostility; witnessed theft drops Oracle Standing & marks Wanted across raids until cleared via restitution fine or penance relic.
- Escaped Thief Goblin deposits stolen item into a real lootable Goblin Burrow Stash (`Hold F` recovers exact stolen item!).
- All existing 12 suites + all new Phase 6 suites pass on NVMe `C:` (`0` errors) + live RTX 3070 Ti 1920×1080 GPU captures verified visually!

---

## Phase 7 — Audio Wave 2 Polish + Multiplayer Trio Co-op (`ENetMultiplayerPeer`)
- **7A — Audio Wave 2 (Python REST):** Generate remaining manifest SFX, full-length biome tracks in your chosen style(s), distinct Organic/Fracture/Cyber-Occult spatial ASCII seam hum, and expanded Ancient Hacker + Three Wizards voices.
- **7B — Multiplayer Trio Co-op:** Host/Join LAN & direct-IP `ENet` lobby reusing Phase 6's clean Sanctuary data services, server-authoritative crystal/chest/foraging/guard/goblin sync, and 3 distinct Wizard specializations (`Arcane Striker`, `Chrono-Binder`, `Astral Warden`) with revive & shared Waystone extraction.

---

## Phase 8 — Full-Scale Original World (Bright Sands Dimensions, `~1.5–2.0 km`) + Single-Player Campaign Arc
- Scale **1.44 Floppy's own original cozy dark-fantasy world** up to the **open-world dimensions and traversal scale of Bright Sands (*The Cycle: Frontier*)** (~`1.5 km × 1.5 km` to `2.0 km × 2.0 km` playable basin, streamed via active neighborhood chunks + geographically consistent macro-LOD distant vistas) — **without** copying Bright Sands' layout or POI floorplan (the old `game/province/` layout copy is deprecated and retained only as a historical archive).
- Bring the battle-tested Phase 6–7 extraction, Sanctuary Hub, mountainside-integrated strongholds, foraging, backpack, goblin, and Trio Co-op systems onto the full-scale original world, adding multi-objective Single-Player Story missions against the Ancient Hacker.
