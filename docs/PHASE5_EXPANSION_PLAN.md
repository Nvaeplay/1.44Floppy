# 1.44 Floppy — Phase 5 Expansion Architecture & Contract

> **Lead Development Agent Shared Contract** — Guarantees millimeter-accurate coordinates, clean APIs, and strictly disjoint file ownership across Waves 1–3.

## 1. 4× World Expansion (`44 m × 44 m` → `88 m × 88 m`, 8 Regions)

- **Bounds:** `HALF := 44.0` (`88 m × 88 m` = `7,744 m²` = **4× previous `1,936 m²` playable area**).
- **Grid:** `CELL := 0.5`, `SIDE := 177` (covers `-44..+44` with identical `31,329` vertex count to keep baking & rendering fast, OR `CELL := 0.4`, `SIDE := 221` — Builder 1A keeps build & frame time crisp!).
- **Inner Core (`[-20..+20]`):** Preserves all 4 beloved original pockets (`sanctuary`, `citadel`, `root_hollow`, `waystone_cove`), bridge, waterfall, pier, and Waystone Cove cleanly while seamlessly opening trails outward into the 4 new outer territories!
- **8 Named Regions (`REGIONS` in `cozy_layout.gd`):**

| # | ID | Name | Center `(x, z)` | Warp `(x, y, z)` | Vibe & Purpose |
|---:|---|---|---|---|---|
| 1 | `sanctuary` | Moonlit Bridge & Overlook | `(6, 8)` | `(10.0, 0.4, 12.0)` | Cozy starter lantern bridge & overlook |
| 2 | `citadel` | Oracle's Bastion & Keep Terrace | `(8, -9)` | `(8.0, 2.0, -5.4)` | Courtyard & **3-Floor Explorable Medieval Castle** (`X: 8..28, Z: -28..-12`) |
| 3 | `root_hollow` | Whispering Root-Hollow | `(-9.5, -8)` | `(-6.0, 1.2, -9.0)` | Gnarled forest, mushrooms, Scavenger & Thief goblins |
| 4 | `waystone_cove` | Sunken Waystone Cove | `(-9.5, 9)` | `(-6.0, 0.3, 10.6)` | Primary SW Extraction Waystone & pier |
| 5 | `emerald_fen` | Emerald Fen & Herbalist Glade | `(30, 12)` | `(28.0, 0.5, 11.0)` | Peaceful eastern forest clearing, streams, wooden bridge, herbalist ruin, medicinal herbs, wild berries, mushrooms |
| 6 | `oracle_highlands` | Starlit Moor & Oracle Terrace | `(16, -34)` | `(16.0, 3.0, -34.0)` | Elevated northern moor, standing stones, **Northern Waystone Extraction Gateway** at `(26, -35)`, reachable via mountain trail AND Castle North Postern exits, rare glowing mana plants & crystals |
| 7 | `briar_deep` | Briarwood Deep & Goblin Hollow | `(-31, -14)` | `(-28.0, 1.4, -14.0)` | Dense dangerous western forest, hidden root cave/grotto (`(-35, -24)`), secluded fungi/roots, **Thief & Aggressive Goblin** strongholds, Epic/Legendary loot |
| 8 | `sunken_ruins` | Moonfall Ruins & Catacomb Trail | `(-14, 31)` | `(-14.0, 0.4, 29.0)` | Overgrown southern abbey arches, secret vine-curtained passage back to Sanctuary/Cove, magical flowers, Voidglass outcrops, Aggressive goblins |

- **Distant Horizon (`cozy_horizon.gd`):** Pushed cleanly outside `HALF = 44.0` (inner skirt starts at `>= 43.0 m` rim, reaches out to `360 m`) so distant mountains, valley town, abbey, lake, and far citadel frame the expanded 88 m world with zero clipping!

---

## 2. Three-Floor Explorable Castle (`cozy_castle.gd` — Oracle's Bastion)

- **Footprint (Axis-Aligned for airtight multi-floor collision & clean architecture):**
  - `CASTLE_MIN := Vector2(8.0, -28.0)`, `CASTLE_MAX := Vector2(28.0, -12.0)` (`20 m` wide × `16 m` deep).
  - Ground pad leveled smoothly to **`y = 2.0 m`** across `X: [7..29], Z: [-29..-11]` by `cozy_layout.gd`!
  - **Builder 1A (`cozy_regions.gd`):** Removes the old exterior dead-end `FORTRESS` shell overlapping `X: [8..28], Z: [-28..-12]` (keeping the courtyard approach & brazier props clean) so `CozyCastle` owns the monumental 3-floor Bastion cleanly without Z-fighting!
- **Three Interconnected Floors:**
  - **Floor 1 (`y = 2.0 m`, height `4.2 m`):**
    - **South Grand Entrance Arch** at `(15.0, 2.0, -12.0)` (`3.6 m` wide open portal straight off the Citadel terrace!).
    - **Grand Entrance Hall** (central nave with stone pillars, royal-indigo Oracle banners, hanging iron sconces, lore lectern #1).
    - **West Guard Post & Barracks** (weapon racks, stone benches, bunk alcove, armor stands, Neutral Guard patrol beat, lore plaque #2).
    - **East Stone Corridor & Cloister Archive** (arched gallery leading to **East Side Arch Exit** at `(28.0, 2.0, -18.0)` toward `emerald_fen` and **North Postern Gate Exit** at `(18.0, 2.0, -28.0)` toward `oracle_highlands`!).
    - **SW Spiral Staircase Tower** centered at `(11.0, y, -15.0)` (`radius = 2.2 m`): continuous walkable helical stone steps climbing `y = 2.0 → 6.2 m`!
  - **Floor 2 (`y = 6.2 m`, height `4.2 m`):**
    - **Expansive Grand Arcane Library:** Towering floor-to-ceiling dark-oak bookshelves (`3.8 m` tall filled with colored book rows), **tall wooden library ladders** leaning against upper shelves, reading tables with glowing candles & open tomes, lore lecterns #3 & #4.
    - **Hidden Room / Secret Library Vault** (SE corner behind a recessed false-bookshelf passage at `X: 23..27, Z: -16..-12.6`, narrow entry gap — holds hidden high-tier chest & ancient scroll!).
    - **North Postern Skybridge / Ramp Exit** at `(18.0, 6.2, -28.0)` descending smoothly down a stone ramp outside to `(18.0, 3.0, -33.5)` in `oracle_highlands`!
    - **NE Spiral Staircase Tower** centered at `(25.0, y, -25.0)` (`radius = 2.2 m`): continuous walkable helical stone steps climbing `y = 6.2 → 10.4 m`!
  - **Floor 3 (`y = 10.4 m`, height `4.4 m` + crenellated roof/spires up to `y = 19.5 m`):**
    - **Oracle Sanctum & Magical Study Chambers:** Star-charted stone floor dais, rotating celestial astrolabe/orrery centerpiece, alchemical & arcane study desks, lore lecterns #5 & #6, **2 Robed Oracle Scholars** studying star-code.
    - **Protected Reliquary Vault** (north-west alcove): marked protected high-value chests (Epic/Legendary spells & relics) watched by **Elite Neutral Oracle Guards**.
    - **South-West Battlement Balcony Overlook** (`X: 8.5..15.5, Z: -14.5..-12.2`): open crenellated stone balcony overlooking the entire expanded 88 m world & distant Macro-LOD valley!
- **Elevation-Aware Queries & Camera Cutaway:**
  - `castle.contains_xz(x, z) -> bool`
  - `castle.height_at(x, z, ref_y) -> float` (returns `NAN` if outside castle & ramps; smoothly tracks F1 / Stair1 / F2 / Stair2 / F3 / North Ramp around `ref_y`!)
  - `castle.is_walkable_at(x, z, ref_y) -> bool`
  - `castle.is_blocked_at(x, z, radius, ref_y) -> bool` (checks walls, pillars, bookshelves, closed parapets at the current floor only!)
  - `castle.current_floor_for(pos: Vector3) -> int` (`0` = outdoors, `1` = F1, `2` = F2, `3` = F3)
  - `castle.update_cutaway(player_pos: Vector3, is_first_person: bool)` (hides floors & roof above `player_floor` in 2.5D/OTS; shows ceilings in First-Person!)
  - `castle.get_nearest_lore(pos: Vector3, max_dist := 2.4) -> Dictionary` & `castle.get_protected_zones() -> Array[Dictionary]`

---

## 3. Neutral Oracle Guards (`cozy_guards.gd`)

- **Faction Lore:** *The Vigilant Wardens of the Astral Order* — silver-armored, indigo-tabard halberd guards serving the **Oracles of the Bound Sector**, who built the Bastion to lock away ancient star-code spells and prevent the Ancient Hacker from corrupting the province.
- **Behavior:**
  - `NEUTRAL_PATROL` by default across Castle Floors 1, 2, and 3 (plus 1 courtyard gate sentry).
  - Never attack peaceful explorers walking permitted halls or reading lore!
  - `SUSPICIOUS_WARN` when player approaches a **Protected Reliquary Chest** or lingers behind the vault rope (shows warning toast + `guard_halt` audio).
  - `HOSTILE_CHASE` → `TELEGRAPH` → `ATTACK` **ONLY** when:
    1. Player hits/provokes any guard (`check_bolt_hit` / `provoke()`), OR
    2. Player opens/steals a **Protected Oracle Chest** (`report_theft(pos, item_name)`) while any guard is within witness range (`14 m` on the same floor)!
  - Drops guard-vault token/xp & respawns cleanly on expedition reset (`R`).

---

## 4. Interactive Vegetation & Consumables (`cozy_economy.gd` + `cozy_foraging.gd`)

- **New Foraged Items in `cozy_economy.gd`:**
  - `twilight_cap` (**Twilight Cap Mushroom**, Common, `forage`, `14 g`, usable: `+20 HP`)
  - `moonveil_shroom` (**Moonveil Mushroom**, Uncommon, `forage`, `38 g`, usable: `+38 HP`)
  - `silverleaf_herb` (**Silverleaf Herb**, Common, `forage`, `18 g`, usable: `+24 HP`, crafting: `Alchemy`, `Healing Salve`)
  - `duskberry_cluster` (**Duskberries**, Common, `forage`, `12 g`, usable: `+10 HP`, `+35 Stamina`)
  - `starbloom_lily` (**Starbloom Lily**, Rare, `forage`, `75 g`, crafting: `Potion Reagent`, `Arcane Brew`)
  - `aether_fern` (**Glowing Aether Fern**, Epic, `forage`, `145 g`, usable: `+35 Mana`, crafting: `Mana Infusion`)
  - `gloomroot_tuber` (**Secluded Gloomroot**, Rare, `forage`, `90 g`, usable: `+25 HP`, `+20 Mana`, crafting: `Deep Tonic`)
- **Regional Interactive Nodes (`cozy_foraging.gd`):** ~38–48 interactive botanical nodes thoughtfully placed across all 8 regions by biome (making mushrooms visibly collectible while leaving decorative ferns/reeds/trees non-collectible scenery!).

---

## 5. Three Distinct Goblin Archetypes (`cozy_creatures.gd`)

Shared `root_goblin.glb` base with unmistakable visual & audio differentiation:
1. **`SCAVENGER`** (moss-green hood, amber eyes, pack): opportunistic wanderer searching clearings & chests (`sanctuary` edge, `root_hollow`, `emerald_fen`), skittish, flees threats.
2. **`THIEF`** (midnight-violet cowl, bright cyan eyes, crouched stalker):
   - Approaches quietly from behind player or nearby foliage (`STALK_BEHIND`).
   - Reaches toward `player.backpack_world_position()` with a visible `0.75 s` **Pickpocket** animation!
   - Calls `on_pickpocket_fn.call(goblin) -> Dictionary` to steal an **ACTUAL eligible item** from `CozyInventory` (never fabricated!) and switches to `FLEE_WITH_LOOT` holding a glowing stolen-loot bundle + bright chase trail!
   - Taking a hit or being caught calls `on_loot_recovered_fn.call(item_dict, pos)` to return the **exact stolen item** to the player!
3. **`AGGRESSIVE`** (crimson war-hood, fiery orange eyes, jagged blade prop, aggressive lunge):
   - Concealed ambush in `briar_deep` & `sunken_ruins` → `AMBUSH` → `RUSH` → `SLASH` (`14` dmg) + **pack rally** (`rally_nearby()` alerts fellow Aggressive Goblins within `12 m`!).

---

## 6. Visible Wizard Backpack (`cozy_player.gd`)

- Sculpted medieval adventurer's leather satchel/pack mounted via `BoneAttachment3D` on `wizard.skeleton`'s `Torso` bone (moves/bobs naturally with `Idle`/`Walk`/`Cast`!).
- Supports `set_satchel_visual(tier: int, fill_ratio: float)` (`tier 0..3`: cloth pouch → weathered leather satchel w/ bedroll → reinforced arcane pack w/ crystal vial → master relic pack w/ gold trim & twin vials; vial glow scales with `fill_ratio`).
- Exposes `backpack_world_position() -> Vector3` as the exact physical target for Thief Goblin pickpocketing!

---

## 7. Disjoint Wave Ownership (Zero File Conflicts)

| Wave | Builder | Owned Files |
|---|---|---|
| **1A** | World Expansion Builder (`claude-opus-5-6`) | `cozy_layout.gd`, `cozy_regions.gd`, `cozy_horizon.gd`, `verify_cozy_world.gd` |
| **1B** | Castle, Lore & Neutral Guards Builder (`claude-opus-5-6`) | `cozy_castle.gd` (new), `cozy_guards.gd` (new), `verify_cozy_castle.gd` (new) |
| **1C** | Foraging, Economy & Wizard Backpack Builder (`claude-opus-5-6`) | `cozy_economy.gd`, `cozy_foraging.gd` (new), `cozy_player.gd`, `verify_cozy_economy.gd`, `verify_cozy_foraging.gd` (new) |
| **2A** | Three Goblin Archetypes Builder (`claude-opus-5-6`) | `cozy_creatures.gd`, `verify_cozy_goblins_archetypes.gd` (new) |
| **2B** | Phase 5 Sound Design Builder (`claude-opus-5-6`) | `audio_manifest.json`, `cozy_audio.gd`, `verify_cozy_audio.gd` |
| **3** | Lead Integration Builder (`claude-opus-5-6`) | `cozy_crystals.gd`, `cozy_loot.gd`, `cozy_hud.gd`, `cozy_inventory_ui.gd`, `cozy_main.gd`, `verify_cozy_lab.gd`, `capture_phase5_showcase.gd` (new) |
