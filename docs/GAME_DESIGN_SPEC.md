# 1.44 Floppy: Three Wizards vs. the Hacker Man — Consolidated Game Design Specification

> **Locked via Lead Designer / Systems Architect `/grill-me` Interview (2026-12-24).** Single authoritative design spec reconciling Phases 1–5 and locking the exact rules for Phase 6+ without contradictions.

---

## 1. Core Identity & Atmosphere
- **Genre:** Cozy-yet-mysterious **Dark Fantasy Magical Extraction RPG** (*Hollow Knight* / *Outer Wilds* folklore calm in Sanctuary & outer glades contrasted against stealth, vertical castle heists, and goblin chases in dangerous territories).
- **Thematic Signature:** Medieval folklore & gothic architecture overlaid with subtle **selective ASCII-reality fractures** (`1.44 MB` partition lore — the Ancient Hacker's code bleeding through seams, Voidglass, portals, and forbidden Oracle manuscripts).
- **Camera Philosophy (Locked Q2):** **Free player choice everywhere.** `C` (`2.5D Diorama` ↔ `Third-Person OTS`) and `P` (`First-Person`) remain unlocked at all times and are never forced. Every stealth, theft, and interior system must therefore communicate cleanly through **spatial audio + HUD directional/status feedback** as well as visual animation.

---

## 2. Expedition Risk, Safe Pocket & Extraction Loop (Locked Q1)
- **Soft Extraction + Soul-Bound Safe Pocket:**
  - **Success:** Channel `Hold F` (`5.0 s`) at any **Ancient Waystone Extraction Gateway** (`waystone_cove` or `oracle_highlands`) to bank all carried satchel items into persistent storage (`%LOCALAPPDATA%\1.44Floppy\expedition_profile.json`).
  - **Defeat / Failed Expedition:** Forfeits unextracted loot in the main satchel **except items tucked inside the Soul-Bound Safe Pocket** (`1` slot at Tier 0–1 backpack, expanding to `2` slots at Tier 2–3!).
  - **Always Kept Across Defeats:** Equipped Wizard Backpack tier, unlocked permanent spells, crafted Staff Focus upgrades, Oracle Faction Standing, Banked Gold, and Banked Stash.

---

## 3. World Architecture & Target Scale Path (Updated 2026-12-25)
- **Current Playable Slice — The Moonlit Basin (`game/cozy_lab/`, currently `88 m × 88 m`, 8 interconnected regions, `4,348 m²` playable + 3-floor mountainside Castle):** Vertical-slice raid map covering Sanctuary, Oracle's Bastion (3 floors + North Postern & East Arch exits), Whispering Root-Hollow, Sunken Waystone Cove, Emerald Fen & Herbalist Glade, Starlit Moor & Oracle Terrace (2nd Waystone), Briarwood Deep & Goblin Hollow (Root Grotto), and Moonfall Ruins.
- **Long-Term Target World Dimensions — Bright Sands Scale (*The Cycle: Frontier*), Original Geography Only:**
  - **Layout copying is deprecated:** Do **NOT** copy Bright Sands' layout, POI arrangement, or map geometry (the earlier `game/province/` prototype remains preserved purely as a historical archive).
  - **Target playable dimensions:** Eventually scale **1.44 Floppy's own original cozy dark-fantasy world** up to the **overall dimensions and traversal scale of Bright Sands** (`~1.5 km × 1.5 km` to `~2.0 km × 2.0 km` open extraction basin, roughly `2–4 km²` total footprint, streamed through an active neighborhood window with geographically consistent macro-LOD distant vistas).
  - **Scaling discipline:** Grow the original world organically (rolling valleys, mountain-integrated strongholds, deep forests, ruins, rivers, and multiple extraction routes) rather than inflating empty flat ground or pasting Bright Sands' floorplan.

---

## 4. Sanctuary Progression Hub — Hybrid Architecture (Locked Q3)
- **Physical Cozy Stations in Sanctuary** backed by pure, multiplayer-ready data services (`CozyShop`, `CozyCrafting`, `CozySpellbook`, `CozyReputation`) so a future Phase 7 Co-op Trio lobby UI can reuse the exact same APIs without duplicating logic:
  1. **Quartermaster & Satchel Tailor Stall** (Sanctuary): Sell banked stash, buy raid provisions, and purchase **visible Wizard Backpack upgrades** (`Tier 0 → Tier 1 → Tier 2 → Tier 3`), immediately updating carried slot count, weight cap, Safe Pocket capacity (`1 → 2`), and the live bone-attached backpack model on the wizard's cloak!
  2. **Herbalist's Cauldron / Alchemy Bench** (Sanctuary): Brew upgraded consumables & tonics from foraged regional plants (`Twilight Cap`, `Moonveil Shroom`, `Silverleaf Herb`, `Duskberries`, `Starbloom Lily`, `Aether Fern`, `Gloomroot`) + crystal shards.
  3. **Arcane Spell Lectern** (Sanctuary): Permanently unlock & equip new spells and craft **3 Staff Focus tiers** (`Aetherite` → `Voidglass` → `Astral Heart`) using extracted crystals, Oracle Standing, and Castle spellbooks.

---

## 5. Oracle's Bastion, Faction Reputation & Stealth Heist (Locked Q4)
- **Vertical Floor Risk & Reward (Live in Phase 5):**
  - **Ground Floor (`F1`):** Entrance Hall, Guard Barracks, East/North exits — public access, Common loot, Neutral Wardens.
  - **Second Floor (`F2`):** Towering Grand Arcane Library (`3,143` books, ladders), Study Rooms, Hidden Bookshelf Vault, North Postern Skybridge — Rare ingredients & `Oracle Codex Folio` spellbooks.
  - **Third Floor (`F3`):** Oracle Sanctum (Golden Scrying Orb, Robed Oracles), Battlement Overlook, Crimson-Roped Restricted Vault — Epic/Legendary artifacts (`Astral Ward Grimoire`, `Sector-Zero Astrolabe`) & Elite Vault Wardens.
- **Persistent Oracle Standing (`Outsider → Seeker → Acolyte → Trusted`):**
  - Turning in corrupted crystals or Ancient Hacker anomalies to the Oracles / Sanctuary Lectern raises standing → unlocks peaceful Floor 2–3 Vault privileges, lower Spell Lectern costs, and exclusive Oracle spells.
  - **Stealth Heist Rule:** Unwitnessed looting of a protected Vault chest triggers **no alarm**. Witnessed theft (a Warden within line-of-sight / `14 m` on the same floor) or attacking a Warden immediately flags guards hostile, lowers Oracle Standing, and marks the wizard **Wanted** across raids until cleared via a **Gold Restitution Fine** or turning in **Penance Relics**.

---

## 6. Magic Progression, Staff Focuses & Forbidden Scrolls (Locked Q6)
- **Starter Kit (Live):** `Arcane Bolt` (`12 MP`), `Aether Surge` (`24 MP`, 2 dmg), `Arcane Aegis` (`20 MP`, 3 s ward).
- **3 Unlockable Core Spells (Phase 6 — Sanctuary Spell Lectern):**
  1. **Phase Blink (`16 MP`):** Short directional arcane warp (`4.5 m`) — catches fleeing Thief Goblins, escapes Aggressive ambushes, or slips past Warden sightlines.
  2. **Aether Snare (`18 MP`):** Ground-targeted arcane tether that roots/slows Thief Goblins, Aggressive Goblins, Skeletons, or pursuing Wardens for `3.5 s`.
  3. **Starlight Nova (`28 MP`):** Radial arcane pulse (`4.5 m` radius) dealing `1` damage + knockback and briefly revealing concealed ambushers & ASCII seams.
- **3 Craftable Staff Focus Tiers:**
  - *Tier 1 — Aetherite Prism:* `+15%` crystal siphon speed, `+15` max Mana (`115 MP`).
  - *Tier 2 — Voidglass Conduit:* `-12%` spell Mana cost, `+30` max Mana (`130 MP`).
  - *Tier 3 — Astral Heart Core:* `+25%` siphon speed, `-18%` spell cost, `+50` max Mana (`150 MP`).
- **One-Use Forbidden Scrolls:** Rare single-use scrolls looted from Castle Floors 2–3 (`Scroll of Time-Stop Ward`, `Scroll of Astral Recall`, `Scroll of Chain Surge`) — cast inside a raid for `0 MP` with dramatic impact, or extract & sell/study for high value!

---

## 7. Thief Goblin Fairness & Burrow Recovery Stash (Locked Q5)
- **Safe Pocket Immunity:** Thief Goblins can **never** steal items placed in the Soul-Bound Safe Pocket.
- **Readable `1.0 s` Telegraph:** Widens pickpocket reach-and-tug window from `0.75 s` to `1.0 s` with louder backpack-tug audio, visible pack shake, and urgent directional HUD indicator (*"Goblin tugging your satchel!"*) so First-Person, OTS, and 2.5D players alike can dash, blink, or spin to interrupt.
- **Goblin Burrow Recovery Stash:** If a Thief escapes the `12 s` chase window with a stolen item from the main satchel, the item is **not deleted** — it is deposited into that Thief's nearby **Goblin Burrow Stash** (`Hold F` lootable den container marked with a faint chase glint) for the remainder of that raid so the wizard can mount a rescue raid before extracting!

---

## 8. Audio & ElevenLabs Architecture
- **Pipeline:** Pure local Python REST pipeline ([generate_elevenlabs_sfx.py](file:///K:/Data/Code/Projects/1.44Floppy/game/cozy_lab/tools/generate_elevenlabs_sfx.py) / [generate_elevenlabs_pilot.py](file:///K:/Data/Code/Projects/1.44Floppy/game/cozy_lab/tools/generate_elevenlabs_pilot.py)) — ElevenCreative MCP removed to prevent LLM quota bloat.
- **Phase 6 Policy:** **0 ElevenLabs API credits spent during Phase 6** (new Sanctuary station / spell / snare / blink / burrow cues added cleanly to `audio_manifest.json` + crisp procedural synths).
- **Phase 7 Audio Wave 2:** Dedicated ElevenLabs batch generation pass using the remaining `~128,751` Creator credits once Phase 6 mechanics are locked.

---

## 9. Multiplayer & Single-Player Coexistence
- Every Phase 6 progression module (`CozyShop`, `CozyCrafting`, `CozySpellbook`, `CozyReputation`, `CozyInventory` Safe Pocket) is architected as a **pure, deterministic, JSON-serializable state service** cleanly separated from Godot UI & 3D scene nodes — enabling **Phase 7 Trio Co-op (`ENetMultiplayerPeer`)** without rewriting economy, spell, or reputation logic.

---

## 10. Standing Asset Retention & Tier-Repurposing Policy
- **Retain ALL generated 3D/art assets permanently** — never delete or overwrite earlier/simpler Version A assets when creating refined Version B models.
- **Repurpose earlier assets into progression tiers & world variety** to conserve tokens and enrich visual progression:
  - **Wizard Backpacks:** Version A satchel serves as starter **Tier 0–1** (`Worn Cloth Pouch` / `Weathered Leather Messenger Satchel`); Astra 6.3's refined `backpack_v2.glb` serves as upgraded **Tier 2–3** (`Arcane Explorer's Pack` / `Master Relic Satchel`, with enhanced gold/crystal trim at Tier 3).
  - **Chests & Reliquaries:** Earlier wooden `loot_chest.glb` serves Floor 1 / outer common chests; Astra 6.3's ornate `castle_reliquary_chest_v2.glb` serves protected Floor 2–3 Oracle Vault chests.
  - **Flora, Crystals, Ruins & NPCs:** Earlier models remain available for common/outskirts variants and live `[U]` A/B comparison while refined Version B models elevate higher tiers, upgraded hubs, and focal landmarks.
