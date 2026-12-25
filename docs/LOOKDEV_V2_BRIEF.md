# 1.44 Floppy: Three Wizards vs. the Hacker Man — Look-Dev v2 Brief

> **Visual Direction:** Intermediate **stylized painterly 3D** sitting between our crisp `480×270` pixel-art diorama (`game/diorama/`) and *The Cycle: Frontier*'s graphic stylized-PBR fidelity—preserving our dark-fantasy purple/cobalt/amber/crimson identity while elevating immersion for 1080p province exploration and first-person Legendary zone combat.

---

## 1. Locked Design Pillars

### Dual-Mode Universe (Shared World, Assets & Lore)
- **Multiplayer Trio Extraction *(Primary Development Focus)*:** 3-wizard squads with distinct magical specializations (Scout/Reveal, Ward/Barrier, Hex/Alchemist) dropping into a cursed dark-fantasy province, looting folklore relics, surviving the **Corruption Storm**, and extracting via **Ancient Waystone Gateways**, **Ritual Circles**, or **Quiet Escape Wells**.
- **Single-Player Story Campaign *(Separate Coexisting Mode)*:** Preserves the original *Three Wizards vs. the Hacker Man* narrative arc in the same universe, running the exact same host/server-authoritative Godot simulation locally with zero duplicated systems.

### Storage & Asset Discipline (`20–22 GB` Target · `30 GB` Hard Cap)
- Shared `512×512`–`1024×1024` painterly texture libraries (`Linear` mipmapped filtering, VRAM-compressed in cooked builds—no duplicated embedded textures per `.glb` at scale).
- Streamable `64 m` world chunks (`10×10` grid for the `640 m × 640 m` province), `MultiMeshInstance3D` instancing for trees/rocks/flora/crystals, and proximity-pooled dynamic lights.
- Preserved baselines untouched: `build/floppy.exe` (`91,648` B), `game/diorama/` (`165/165` pixel-3D art reference), `game/diorama/blender_spike/`.

### Bright Sands–Inspired Original Province Geography
- Winding **central cobalt river** bisecting the map from NW highlands through a central split moat/lake down to a SE Cobalt Lagoon, with tiered waterfalls and **4 arched lantern stone bridges**.
- **Center (Contested Hub):** **Grand Dark-Fantasy Citadel** (4 cardinal gatehouses, curtain walls, towering Gothic keep, hidden emerald-circuit vault), Crystal Quarry, North Relay Obelisk.
- **NW (Extreme / Legendary):** Gnarled Violet Jungle, Thornhold Camp, **Fallen Obsidian Monolith Wreck** (buried ancient-tech superstructure exposed by `Tab` Reveal).
- **N/NE (Low–Mid):** Sanctuary Overlook (safe drop), Waterfall Sanctum, Plumwood Camp, Astral Signal Spire, Amethyst Rock Pools.
- **SW (Moderate):** Blightmire Swamp, Stilt-Coven raised boardwalk camp, Sunken Crystal Mine, West Tithe Depot.
- **S/SE (High Traffic):** Arcane Collegium, Aqueduct Cisterns, Alchemist Vault, Leyline Forge, Cobalt Lagoon & South Relay.
- **Extraction Sites:** 5 **Ancient Waystone Extraction Gateways** (`waystone_gateway.glb`) around key overlooks & riverbanks.

### Dual-Camera Hybrid & Controls
- **Isometric Province Exploration:** Modern League-style `WASD` movement decoupled from independent mouse cursor aiming (ground reticle, Left Click / `Z` / `Space` casts, `Shift` sprint) + live **`M` toggle for classic Left-Click-to-Move**. Native **1080p** (`F11` fullscreen + `V` resolution preset toggle) + live **`Tab` Circuit Reveal**.
- **First-Person High-Danger Legendary Zones:** Seamless `650 ms` transition into first-person staff combat with the royal-violet scalloped wizard hat brim framing the top 2–5% of FOV and the gnarled cyan-crystal staff raised in the lower-right (full framing spec in [SOL_CONCEPT_DIRECTION.md](lookdev_v2/SOL_CONCEPT_DIRECTION.md)).

### Folklore Loot, Visible Medieval Satchels & Enemies
- **5 Folklore Loot Tiers (`Common` → `Legendary`):** Cloaks, enchanted staves/weapons, spellbooks/grimoires, scrolls, and folklore relics—Legendary vault artifacts subtly expose emerald-cyan ancient-tech traces under `Tab` Reveal.
- **Visible Tiered Medieval Satchels:** 4 physically modeled worn cloth/leather bags strapped across the wizard's cloak/hip (*Patched Burlap Herb-Pouch* → *Weathered Leather Messenger* → *Buckled Archivist's Scroll-Satchel* → *Runed Reliquary Field Pack*).
- **Enemies:** Wide bow-legged ***Ghosts 'n Goblins* Skeleton Warriors** (torch left, notched cutlass right, crimson eyes burning through `Tab` Reveal, stepped stop-motion animations) + **Mischievous Loot-Seeking Scavengers** (*Bone-Prowler Imp*, *Hooded Root-Goblin*, *Lantern-Snatcher Sprite*) with distinct first-person audio cues and recoverable glint trails when they swipe loot.

### Model Routing & Deferred Public Git Plan
- **Core concepts & concept plates:** `codex` / `gpt-6.2-sol` (`high`).
- **Blender & Godot builds:** `claudeAgent` / `claude-opus-5-6` (`high`) → Tier 1 fallback `antigravity` / `claude-opus-5-5` → Tier 2 fallback `codex` (`gpt-6.2-sol` / `gpt-6.3-astra`) + timed Claude retry.
- **Public GitHub Repo:** Held local until user reviews the base build; then `.gitignore` + **Git LFS** + secrets audit + public push.

---

## 2. Visual Studies & Prototype Assets

### Concept Plates (`docs/lookdev_v2/concepts/`)
1. [01_env_river_castle.jpg](lookdev_v2/concepts/01_env_river_castle.jpg) — Isometric dark-fantasy river valley, Grand Gothic Citadel center, bridges, violet jungle rim, foreground cyan Waystone Gateway.
2. [03_extraction_storm.jpg](lookdev_v2/concepts/03_extraction_storm.jpg) — Corruption Storm extraction: chibi crescent-moon wizard sprinting past rising torch-skeleton toward Waystone Gateway under crimson lightning & emerald circuit seams.
3. [sol_02_legendary_treeline.png](lookdev_v2/concepts/sol_02_legendary_treeline.png) (`gpt-6.2-sol` High) — First-person Legendary treeline combat POV (wizard hat brim, raised cyan crystal staff, 2 *Ghosts 'n Goblins* skeletons, lurking Hooded Root-Goblin scavenger, split-crown altar).
4. [sol_04_05_loot_and_satchels.png](lookdev_v2/concepts/sol_04_05_loot_and_satchels.png) (`gpt-6.2-sol` High) — 5-tier folklore loot pedestals + 4-tier visible medieval cloth/leather satchel progression on the wizard.
5. Full Art & Concept Direction Bible: [SOL_CONCEPT_DIRECTION.md](lookdev_v2/SOL_CONCEPT_DIRECTION.md).

### Stylized Painterly 3D Prototype `.glb` Assets (`game/diorama/assets/lookdev_v2/`)
- **Skeleton Warrior (`skeleton_stylized.glb`):** **Verified PASS** (`7,956` tris: `SkeletonBody` `7,572` + `SkeletonGlow` `384`; `1.553 m` tall; 10 bones; `15` painterly `512×512` `Linear`-filtered PBR textures with normal/roughness/metallic/emission; 4 stepped 20-track clips: `Idle`, `Walk`, `Attack`, `Collapse` collapsing to `max_y = 0.3995 m`; `Torch`-bone-local flame center `Vector3(0.0134, 0.4540, 0.0207)`; `check_skeleton_v2.gd` `RESULT: PASS`; visual turnaround `game/diorama/assets/lookdev_v2/skeleton_stylized_turnaround.png` verified).
- **Ancient Waystone Extraction Gateway (`waystone_gateway.glb`):** **Verified PASS** (`8,423` tris: `WaystoneBody` `7,097` + `WaystoneGlow` `1,326`; `4.39 m` wide × `4.75 m` tall; `21` painterly `512×512` `Linear`-filtered PBR textures; `check_waystone_v2.gd` `ALL CHECKS PASSED`; visual turnaround `game/diorama/assets/lookdev_v2/waystone_turnaround.png` verified—carved runic amethyst arch, glowing emerald floppy keystone seal, swirling cyan portal veil, floating rune halos, flanking braziers, crimson storm mood).
