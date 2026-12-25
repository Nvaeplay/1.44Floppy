# 1.44 Floppy — Magical Extraction Phase Shared Checklist

> **Lead Development Agent Coordination Board** — Single source of truth across all 5 specialized agents so every module locks together with zero file conflicts or API drift.

- **Target Scene:** `game/cozy_lab/cozy_lab.tscn` (4× interconnected cozy pockets, 3 live perspectives `C`/`P`, 3 art styles `V`, selective ASCII `G`, monumental Gothic Citadel, Macro-LOD distant valley vista).
- **Preserved Baselines (Strictly Off-Limits):** `game/diorama/`, `game/province/`, `build/floppy.exe` (`91,648` B), `src/`, `tools/`, `game/scenes/`, `game/rig_bench/`.
- **Keybinding Contract (Conflict-Free):**
  - `Tab` → Open / Close **Inventory Satchel & Audio/Magic Overlay**
  - `B` / `~` → Toggle **Circuit Reveal** (cleanly moved off `Tab`!)
  - `F` (Hold) → **Contextual Action:** Magical Crystal Siphon (`0` Mana), Open Loot Container, or Channel Waystone Extraction
  - `LMB` / `Z` / `Space` → Cast Active Spell (`Arcane Bolt` `12` Mana / `Aether Surge` `24` Mana)
  - `4` / `Scroll` → Cycle Active Offensive Spell
  - `5` / `Ctrl` → Cast **Arcane Aegis Shield** (`20` Mana, `3.0 s`)
  - `Shift` → Sprint (consumes Stamina; disabled during Exhaustion recovery)
  - `C` / `P` / `V` / `G` / `X` / `M` / `Q-E` / `1-3` / `T` / `H` / `F1-F4` / `F11` / `R` / `Esc` → Preserved intact!

## Shared Agent Ownership & Status

| # | Agent | Owned Files | Status |
|---|---|---|---|
| 1 | **Lead Development Agent** | `docs/EXTRACTION_PHASE_CHECKLIST.md`, `docs/MAGIC_SYSTEM_DEBRIEF.md`, `docs/ELEVENLABS_AUDIO_SETUP.md`, `cozy_main.gd`, `cozy_regions.gd` (node handoff), `cozy_creatures.gd`, `verify_cozy_lab.gd`, `capture_extraction_showcase.gd`, GPU QA | **COMPLETE & GPU-VERIFIED (200 ok + 9/9 suites on NVMe C:, 3×1080p Vulkan frames inspected, 0 errors)** |
| 2 | **Inventory & Economy Agent** | `cozy_lab/scripts/cozy_economy.gd`, `cozy_lab/scripts/cozy_inventory.gd`, `cozy_lab/tests/verify_cozy_economy.gd` | **COMPLETE & VERIFIED (155 ok, 0 errors)** |
| 3 | **Gameplay Agent** | `cozy_lab/scripts/cozy_vitals.gd`, `cozy_lab/scripts/cozy_crystals.gd`, `cozy_lab/scripts/cozy_loot.gd`, `cozy_lab/tests/verify_cozy_gameplay.gd` | **COMPLETE & VERIFIED ON NVMe C: (301 ok, 0 errors)** |
| 4 | **Sound Design Agent** | `cozy_lab/scripts/cozy_audio.gd`, `cozy_lab/assets/audio/audio_manifest.json`, `cozy_lab/tools/generate_elevenlabs_sfx.py`, `cozy_lab/tests/verify_cozy_audio.gd` | **COMPLETE & VERIFIED ON NVMe C: (51 cues / 65 sounds, 76ms bake, 0.018ms tick, 0 errors)** |
| 5 | **UI/UX Agent** | `cozy_lab/scripts/cozy_hud.gd`, `cozy_lab/scripts/cozy_inventory_ui.gd`, `cozy_lab/tests/verify_cozy_ui.gd` | **COMPLETE & GPU-VERIFIED ON NVMe C: (192 + 206 ok, 0 errors)** |

## Contracted Cross-Agent Data & Event Interfaces

### Rarity Tiers (Shared by Economy, Crystals, Loot, UI, Audio)
- `common` (`#A7A6AC`), `uncommon` (`#52E088`), `rare` (`#3A7BFF`), `epic` (`#E055FF`), `legendary` (`#FFD850`)

### Five-Tier Crystal Ecosystem (`cozy_economy.gd` + `cozy_crystals.gd`)
| Tier | Crystal Name | Geography / Spawn | Mana Total | Siphon Time | Frag Yield | Unit Value | Crafting / Progression Role |
|---|---|---|---:|---:|---:|---:|---|
| Common | **Miststone** | Open Sanctuary trails & bridge approach | `45` | `1.8 s` | `2–3` | `12 g` | Reliable mana recovery, basic focus powder |
| Uncommon | **Verdant Shard** | Secluded Root-Hollow groves & tree roots | `32` | `2.5 s` | `2–3` | `35 g` | Restorative tonic & stamina elixir reagent |
| Rare | **Aetherite** | Concealed Citadel ruins & wall alcoves | `28` | `3.2 s` | `1–2` | `85 g` | Spell & staff focusing upgrade crystal |
| Epic | **Voidglass** | Guarded Citadel Cloister & ASCII anomaly seams | `14` | `4.2 s` | `1–2` | `190 g` | High-value contraband & void-ward crafting |
| Legendary | **Astral Heart** | Secret elevated cliff / hidden grotto (1 rare spawn roll per run!) | `22` | `5.2 s` | `1` | `480 g` | Advanced arcane progression & master relics |

### Centralized Event-Driven Audio Hooks (`cozy_audio.gd`)
- `play_footstep(surface: String, pos: Vector3, sprinting: bool)`
- `update_breathing(dt: float, stamina_ratio: float, exhausted: bool)`
- `play_spell_event(event: String, spell_id: String, pos: Vector3)` (`charge`, `cast`, `impact`, `shield_up`, `shield_block`, `no_mana`)
- `update_crystal_audio(dt: float, nearest_dist: float, crystal_tier: String, siphoning: bool, progress: float, pos: Vector3)`
- `play_crystal_event(event: String, crystal_tier: String, pos: Vector3)` (`siphon_start`, `crack`, `shatter`, `pickup`)
- `play_loot_event(event: String, rarity: String, pos: Vector3)` (`chest_open`, `discover`, `pickup`, `stack`, `drop`, `full`)
- `play_ui_event(event: String)` (`inv_open`, `inv_close`, `click`, `sort`, `extract_complete`)
- `play_creature_event(event: String, kind: String, pos: Vector3)` (`step`, `telegraph`, `attack`, `hit`, `collapse`, `goblin_scurry`, `goblin_rummage`)
- `update_extraction_audio(dt: float, active: bool, progress: float, threat_near: bool, pos: Vector3)`
- `set_bus_volume(bus_name: String, linear_0_1: float)` (`Master`, `Ambience`, `SFX`, `Music`, `UI`)

## Known External Blockers
- **`ELEVENLABS_API_KEY` not yet configured in environment / `%LOCALAPPDATA%\1.44Floppy\.env`.** Sound Design Agent builds full audio engine, manifest, secure ElevenLabs batch generator script, and procedural fallbacks immediately; real ElevenLabs studio WAV/OGG generation runs seamlessly once user supplies key (see `docs/ELEVENLABS_AUDIO_SETUP.md`).
