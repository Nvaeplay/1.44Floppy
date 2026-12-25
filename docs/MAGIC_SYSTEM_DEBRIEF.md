# 1.44 Floppy — Magic System Audit & Evolution Debrief

> Audited directly from `game/cozy_lab/scripts/cozy_main.gd`, `cozy_player.gd`, `cozy_camera_rig.gd`, `cozy_hud.gd`, and `game/diorama/scripts/staff_bolt.gd` prior to expanding magic for the extraction loop.

## 1. How the Current Magic System Works
- **Architecture:** Spellcasting is currently stateless and resource-free inside `CozyPlayer.step_player()` + `CozyMain._cast()`. Pressing a cast input checks only `cast_cooldown <= 0.0`, plays the `Cast` clip (`0.4167 s`), spawns a `StaffBolt` (`res://diorama/scripts/staff_bolt.gd`), and triggers a 10-glyph colorful ASCII sparkle burst (`CozyAsciiFx.spawn_spell_burst`).
- **Projectile (`StaffBolt`):** Travels from `player.crystal_world_position()` (or first-person staff crystal) at `8.5 m/s` up to `8.5 m` max range along the camera/reticle aim ray, carrying a glowing cyan `OmniLight3D`, a 10-cube trail, and an 8-cube burst on hitting walls or creatures (`_stops_bolt`).

## 2. Currently Available Spells & Abilities
| Ability | Current Implementation | Missing Before This Phase |
|---|---|---|
| **Crystal Staff Bolt** | Single offensive bolt (`8.5 m/s`, `8.5 m` reach, `0.35 s` cooldown) | No mana cost, no alternate spell tier |
| **Circuit Reveal** | Visual world-state shift (`Tab` → moving to `B` / `~`) | Unchanged (stays utility/lore lens) |
| **Defensive Magic / Shield** | None | Adding **Arcane Aegis** (`20` Mana, `3.0 s` rune ward blocking enemy hits) |
| **Crystal Siphoning** | None (crystals were purely decorative static meshes) | Adding **Hold `F` Siphon** (`0` Mana cost, beam VFX, mana restore + shatter fragments) |

## 3. Mana Consumption & Recovery (Before vs. After)
- **Before:** No mana pool existed — players could hold `LMB` indefinitely with zero tactical cost, and enemies were non-lethal.
- **After (Extraction Phase):**
  - **Distinct Survival Resources:** Health (`100`), Stamina (`100`), and Mana (`100`) live in `CozyVitals`.
  - **Deliberate Mana Costs:**
    - `Arcane Bolt` (rapid primary): **`12` Mana**, `0.35 s` cooldown, `1` damage.
    - `Aether Surge` (heavy high-velocity piercing bolt, toggled via `4` / scroll wheel): **`24` Mana**, `0.65 s` cooldown, `2` damage (one-shots a Skeleton Warrior or startles/breaks a fleeing Goblin at range!).
    - `Arcane Aegis` (protective ward, `5` / `Ctrl`): **`20` Mana**, `3.0 s` duration, absorbs incoming melee strikes with a bright rune deflection pulse!
  - **No Free Combat Spam:** Passive mana drift is negligible (`0.4/s` calm-only out of combat, pausing during casting) so running low on mana forces real expedition decisions: conserve spells, evade threats, or risk stopping to **siphon a nearby crystal**!
  - **Zero-Cost Siphoning Recovery:** Holding **`F`** near any crystal channels a visible energy stream from the crystal into the wizard's staff at **`0` Mana cost** — guaranteeing recovery even from `0` Mana, while temporarily slowing/rooting the wizard and emitting audible crystalline resonance that raises tension!

## 4. Existing Spellcasting Controls & Clean Evolution
- **Preserved:** `LMB` / `Z` / `Space` casts in `2.5D WASD`, `Third-Person OTS`, and `First-Person` (`RMB` casts in 2.5D Click-to-Move; `RMB` aims tightly over the shoulder in OTS).
- **Added (Zero Conflicts):**
  - **`F` (Hold):** Siphon crystal / Open loot chest / Channel Waystone extraction.
  - **`4` / Mouse Wheel:** Switch active spell (`Arcane Bolt` ↔ `Aether Surge`).
  - **`5` / `Ctrl`:** Cast `Arcane Aegis` defensive ward.
  - **`Tab`:** Open / Close **Satchel Inventory & Magic/Audio Overlay**.
  - **`B` / `~`:** Toggle **Circuit Reveal**.

## 5. Purpose of the Current Magic Interface & How It Evolves
- Previously, `CozyHud` was a developer comparison overlay (Perspective, Art Style, ASCII Mode, Region Banner, Crosshair).
- We preserve all developer lab pills (collapsible with `H`) while integrating a cohesive dark-fantasy **Expedition HUD** at the bottom-left / bottom-center: **Health, Stamina (with exhaustion flash), Mana (with insufficient-mana shake), Active Spell & Aegis indicators, Contextual `[Hold F]` Prompts + Siphon/Extraction Progress Ring, and the `Tab` Satchel Inventory Overlay** displaying carried fragments, loot rarity, weight/slots, and gold value.

## 6. Long-Term Magic Evolution Path
- **Common Miststone** sustains combat runs (high mana, cheap powder).
- **Uncommon Verdant Shards** feed restorative health/stamina potions.
- **Rare Aetherite** upgrades staff focus & unlocks new spell tiers (Frost Lance, Blink Step, Chain Arc).
- **Epic Voidglass** fuels high-tier wards & lucrative contraband sales.
- **Legendary Astral Hearts** unlock master spellbooks, trio-synergy rituals, and high-capacity Reliquary Satchels.
