/goal Implement **Phase 6: Complete Progression Loop, Sanctuary Hub, Soul-Bound Safe Pocket, Expanded Magic, Persistent Oracle Reputation & Fair Thief Burrow Recovery** for *1.44 Floppy: Three Wizards vs. the Hacker Man* (`K:\Data\Code\Projects\1.44Floppy\game\cozy_lab\cozy_lab.tscn`), following `docs/GAME_DESIGN_SPEC.md` and `docs/PHASE6_ROADMAP.md`.

## Architectural Constraints & Standing Rules
- Create and work on feature branch `feat/phase6-progression-loop` off the verified Phase 5 branch/commit (never modify `build/floppy.exe`, `src/`, `tools/`, `game/diorama/`, `game/province/`, `game/scenes/`, `game/rig_bench/`).
- **Zero ElevenLabs API calls / 0 credit spend** in Phase 6 — add all new sound cues cleanly to `audio_manifest.json` + crisp procedural synths in `cozy_audio.gd`.
- Design all new progression services (`cozy_progression.gd`, `cozy_reputation.gd`, `cozy_spells.gd`) as **pure, deterministic, JSON-serializable state classes** decoupled from UI/3D nodes so Phase 7 Multiplayer Trio can plug directly into them.
- Preserve **free camera choice everywhere** (`C` 2.5D/OTS and `P` First-Person always unlocked) and **all 12 existing automated test suites** (`2,353+` checks).
- Deploy to **NVMe `C:`** (`scripts/deploy.ps1`) and run ALL automated verification suites off NVMe `C:` plus capture and visually inspect live **RTX 3070 Ti 1920x1080 Vulkan** showcase frames before concluding.
- Keep parallel Claude Opus 5.6 builders at <= 3 concurrent workers with strictly disjoint file ownership.

## Concrete Deliverables & Measurable Completion Criteria

### 1. Soul-Bound Safe Pocket & Soft Extraction Rules (`cozy_inventory.gd`, `cozy_inventory_ui.gd`)
- Add a dedicated **Soul-Bound Safe Pocket** to `CozyInventory` (`1` slot at Backpack Tier 0–1; expands to **`2` slots** at Backpack Tier 2–3).
- Players can move any eligible item into/out of the Safe Pocket in the `Tab` Satchel overlay (clearly highlighted with a gold/cyan soul-bound frame).
- On expedition defeat (`vitals.defeated`): main satchel unextracted items are forfeited, **Safe Pocket items survive 100% intact**, and equipped Backpack Tier, unlocked spells, Staff Focus, Oracle Reputation, Banked Gold, and Banked Stash are preserved.
- Persist Backpack Tier, Safe Pocket, unlocked spells, Staff Focus tier, and Oracle Reputation cleanly in `%LOCALAPPDATA%\1.44Floppy\expedition_profile.json` (never inside the Git repo; keep `Main.persist_profile = false` test guard intact).

### 2. Hybrid Sanctuary Progression Hub (`cozy_progression.gd`, `cozy_sanctuary_hub.gd`, `cozy_hub_ui.gd`)
- Place **3 physical, cozy, interactable stations** inside **Sanctuary** (`Moonlit Bridge & Overlook`, `0` dynamic lights added past existing budget — reuse warm lantern/emissive glow!) accessible via `[Hold F]` (plus a clean data API reusable by a future multiplayer lobby):
  1. **Quartermaster & Satchel Tailor Stall:** Buy/sell stash items, purchase raid provisions (`Moss Tonic`, `Mana Phial`), and purchase **visible Wizard Backpack Upgrades** (`Tier 1 -> Tier 2 Arcane Explorer's Pack` [14 slots, 22 kg, 2 Safe Pocket slots] -> `Tier 3 Master Relic Satchel` [18 slots, 28 kg, 2 Safe Pocket slots]) that **immediately update `player.set_satchel_visual(tier, fill)`** on the wizard's cloak!
  2. **Herbalist's Cauldron / Alchemy Bench:** Craft at least **5 meaningful recipes** combining foraged regional plants (`Twilight Cap`, `Moonveil Shroom`, `Silverleaf Herb`, `Duskberries`, `Starbloom Lily`, `Aether Fern`, `Gloomroot`) + crystals into upgraded consumables (`Greater Salve` +65 HP, `Trail Runner Elixir` +100 Stamina & 20 s reduced drain, `Aether Draught` +65 Mana, `Deep Restorative` +45 HP / +45 Mana, `Ward Charm`).
  3. **Arcane Spell Lectern:** Permanently unlock **3 new Core Spells** and craft **3 Staff Focus Tiers** (`Aetherite Prism`, `Voidglass Conduit`, `Astral Heart Core`) using extracted crystals, Castle spellbooks (`Oracle Codex Folio`, `Astral Ward Grimoire`), and Oracle Standing!

### 3. Expanded Magic, Staff Focuses & One-Use Forbidden Scrolls (`cozy_spells.gd`, `cozy_vitals.gd`, `cozy_hud.gd`)
- Implement **3 unlockable tactical spells** selectable via `4`/Mouse Wheel (and/or dedicated quick slots) with clear HUD badges & crisp VFX:
  1. **Phase Blink (`16 MP`, 3.0 s CD):** Smooth directional arcane dash (`4.5 m`) honoring 3D Castle floors, terrain walkability, and obstacles without clipping through walls.
  2. **Aether Snare (`18 MP`, 4.0 s CD):** Ground-aimed arcane tether projectile/ring that visibly **roots/slows** Thief Goblins, Aggressive Goblins, Skeletons, or hostile Wardens for `3.5 s`.
  3. **Starlight Nova (`28 MP`, 5.0 s CD):** Radial `4.5 m` burst dealing `1` damage + knockback to nearby hostiles and briefly pulsing ASCII/stealth visibility.
- Apply **Staff Focus Tier bonuses** live in `CozyVitals` & `CozyCrystals` (Tier 1: `+15` max Mana, `+15%` siphon speed; Tier 2: `+30` max Mana, `-12%` spell cost; Tier 3: `+50` max Mana, `-18%` spell cost, `+25%` siphon speed).
- Add **3 rare one-use Forbidden Scrolls** (`scroll_time_ward`, `scroll_astral_recall`, `scroll_chain_surge`) into Castle Floor 2–3 loot tables — usable from `Tab` (or quick-cast) for `0 MP` with dramatic raid effects, or extractable for high gold value!

### 4. Persistent Oracle Faction Reputation & Stealth Heist (`cozy_reputation.gd`, `cozy_guards.gd`)
- Implement persistent **Oracle Standing** (`Outsider` 0 -> `Seeker` 100 -> `Acolyte` 250 -> `Trusted` 500) + `Wanted` bounty state.
- **Stealth Heist:** Opening a `protected` Floor 3 Vault chest triggers **NO hostility and NO reputation loss** if no Warden is within `14 m` on the same floor with clear witness proximity; witnessed theft or attacking a Warden drops Standing, flags guards hostile, and marks the wizard `Wanted` across expeditions until cleared via **Gold Restitution Fine** or turning in a **Penance Relic** at Sanctuary / Ground Floor Clerk.
- Allow turning in corrupted crystals / relics at the Sanctuary Lectern or Floor 1 Clerk to raise Oracle Standing (unlocking peaceful Vault access at `Trusted` and Spell Lectern discounts at `Acolyte+`).

### 5. Fair Thief Goblin Guardrails & Goblin Burrow Recovery Stash (`cozy_creatures.gd`, `cozy_loot.gd`)
- Enforce **100% Safe Pocket immunity**: Thief Goblins inspect ONLY main satchel slots, never Safe Pocket slots.
- Widen pickpocket telegraph to **`1.0 s`** with unmistakable backpack-tug audio, pack rustle, and directional HUD alert so players in First-Person, OTS, or 2.5D can dash/blink/spin to interrupt before theft completes.
- Add **Goblin Burrow Recovery Stashes** (visible mossy den pouches/chests near each Thief Goblin's territory): if a Thief escapes the `12 s` chase window with a stolen item, it **deposits the exact stolen item into its Burrow Stash** (with a glowing trail/marker + HUD toast *"The Thief stashed your <Item> in its burrow!"*) so the wizard can raid the burrow (`Hold F`) to recover their exact item before extracting!

### 6. Phase 6 Procedural Spatial Audio (0 ElevenLabs Spend)
- Add manifest entries & procedural synths in `audio_manifest.json` and `cozy_audio.gd` for: `spell_blink`, `spell_snare`, `spell_nova`, `scroll_cast`, `hub_craft_brew`, `hub_upgrade_pack`, `rep_rank_up`, `burrow_stash_open` (keep `bake_ms < 150 ms`, `0` errors).

### 7. Verification, GPU Proof & Clean Git Delivery
- Add dedicated headless test suites: `verify_cozy_progression.gd` (Safe Pocket, Tailor backpack tier upgrades, Cauldron crafting, Oracle Reputation/Stealth/Wanted/Penance), `verify_cozy_spells.gd` (Phase Blink wall-safety, Aether Snare rooting, Starlight Nova knockback, Staff Focus modifiers, Forbidden Scrolls), and expand `verify_cozy_goblins_archetypes.gd` (Safe Pocket immunity + 1.0 s telegraph + Burrow Stash deposit & recovery) + `verify_cozy_lab.gd`.
- Deploy to NVMe `C:` via `scripts/deploy.ps1` and verify **ALL 14+ automated suites + `--quit-after 30`** pass off NVMe `C:` with **0 failures and 0 engine errors**, and `tools/size.ps1` confirms `build/floppy.exe` untouched (`91,648` B / `5.24%`).
- Create and run `capture_phase6_showcase.gd` on the **RTX 3070 Ti (1920x1080 Vulkan)** capturing and visually inspecting:
  1. `01_sanctuary_hub_stations.png` (Tailor Stall, Herbalist Cauldron, Arcane Spell Lectern + upgraded Tier 2/3 Backpack on wizard)
  2. `02_safe_pocket_and_hub_ui.png` (`Tab` Safe Pocket + Sanctuary Crafting/Tailor/Spell UI overlay)
  3. `03_new_spells_combat.png` (`Aether Snare` rooting goblin / `Starlight Nova` pulse + updated spell HUD)
  4. `04_oracle_reputation_vault.png` (Oracle Standing HUD/Clerk & Stealth Heist vs. Vault Wardens)
  5. `05_goblin_burrow_recovery.png` (Goblin Burrow Recovery Stash & Thief recovery prompt)
- Update `docs/DEV_STATE.md`, commit cleanly on `feat/phase6-progression-loop`, push to GitHub, and deliver a concise verified summary with embedded GPU captures and `<!-- GOAL_COMPLETE -->`.
