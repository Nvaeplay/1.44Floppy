# 1.44 Floppy — Province Architecture Specification (`game/province/`)

> Canonical shared contract for all Milestone 1–3 builders so terrain, modular Blender `.glb` kits, POI placements, bridges, controls, and automated tests lock together with zero coordinate or material mismatches.

## 1. World Scale & Streamable Chunk Grid
- **Dimensions:** `640 m × 640 m` (`X ∈ [-320, +320]`, `Z ∈ [-320, +320]`).
- **Compass:** `-Z = North`, `+Z = South`, `-X = West`, `+X = East`.
- **Chunks:** `10 × 10` grid (`cx, cz ∈ 0..9`), each **`64 m × 64 m`** (`16 × 16` quads = `4 m` spacing = `512` tris/chunk).
- **Collision:** Each chunk owns a `StaticBody3D` + `ConcavePolygonShape3D` built directly from its terrain mesh (collision layer `1` = ground/world). Active chunks stream/enable within Chebyshev distance `<= 3` chunks of the camera focus (`7×7` visible chunks around player; all 100 chunks remain deterministically queryable via `ProvinceTerrain.sample_height(x, z)`).
- **Storage & Texture Discipline:** Shared `512×512` painterly PNG textures in `game/province/assets/textures/` (`Linear` filtering, painted brushwork + crevice AO + roughness variation). All modular `.glb` meshes in `game/province/assets/models/` use contracted material names mapped at runtime by `province_materials.gd`.

## 2. Waterways & Elevations (Bright Sands–Inspired NW → Center → SE Flow)
- **Upper NW River & Gorge (`z < -112`):** Water `Y = 6.0 m`, winding from `(-210, -310)` through `(-110, -230)` to `(-32, -112)`.
- **Upper Waterfall (`(-32, -112)`):** Drops `6.0 m → 2.0 m`.
- **Central Cobalt River & Citadel Moat/Lake (`z ∈ [-112, +120]`):** Water `Y = 2.0 m`. Splits cleanly around the **Grand Citadel Island** `(0, 0)`:
  - West channel passes `(-58, 4)` (spanned by West Citadel Bridge) and `(-42, +68)`.
  - East channel passes `(+62, -12)` (spanned by East Citadel Bridge) and merges into the **Central Lake** around `(+42, +68)`.
  - North channel passes `(-10, -64)` (spanned by North Citadel Bridge).
  - South outflow channel passes `(+66, +104)` (spanned by South Collegium Bridge) to `(+88, +120)`.
- **Lower Waterfall (`(+88, +120)`):** Drops `2.0 m → -1.5 m`.
- **Southern Cobalt Lagoon (`z > +120`, `x > +75`):** Water `Y = -1.5 m`, expanding into an atmospheric coastal basin around `(+140, +210)` to `(+280, +310)`.
- **Blightmire Shallow Bog (`(-172, +138)`, radius `~55 m`):** Shallow translucent bog water at `Y = 2.2 m`; walkable bog islands & Stilt-Coven wooden boardwalks sit at `Y = 2.6..3.3 m`.

## 3. Canonical Named POIs & Leveled Plateau Pads (`province_data.gd`)
Every POI pad is smoothly blended into `ProvinceTerrain.sample_height(x, z)` so buildings sit flush with zero floating corners:

| ID | Name | Bright Sands Counterpart | Quadrant | Risk Tier | Center `(X, Z)` | Pad `Y` | Flat R |
|---|---|---|---|---|---|---:|---:|
| `grand_citadel` | Grand Citadel | Base Camp | Center | Epic | `(0, 0)` | `10.0` | `46` |
| `crystal_quarry` | Crystal Quarry | Dig Site | Center-W | Rare | `(-96, 22)` | `7.0` | `26` |
| `north_relay` | North Relay Obelisk | North Uplink | Center-N | Rare | `(16, -118)` | `12.0` | `20` |
| `gnarled_jungle` | Gnarled Violet Jungle | Jungle | NW | **Legendary** | `(-178, -162)` | `11.0` | `40` |
| `thornhold_camp` | Thornhold Camp | Jungle Camp | NW | **Legendary** | `(-118, -196)` | `11.5` | `24` |
| `fallen_monolith` | Fallen Monolith Wreck | Crashed Ship | Far NW | **Legendary** | `(-236, -226)` | `12.5` | `32` |
| `waterfall_sanctum` | Waterfall Sanctum | Waterfall Labs | N/NE | Uncommon | `(96, -196)` | `10.5` | `26` |
| `plumwood_camp` | Plumwood Camp | Woodcutter Camp | NE | Common | `(188, -158)` | `8.5` | `24` |
| `astral_spire` | Astral Signal Spire | Comms Tower | Far NE | Rare | `(228, -68)` | `15.0` | `24` |
| `amethyst_pools` | Amethyst Rock Pools | Rock Pools / Caverns | East | Uncommon | `(214, 34)` | `5.0` | `26` |
| `sanctuary_overlook` | Sanctuary Overlook *(Spawn)* | Safe Drop Overlook | NE-Central | Common | `(148, -96)` | `9.5` | `22` |
| `blightmire` | Blightmire Swamp | Swamp | SW | Uncommon | `(-172, 138)` | `2.6` | `42` |
| `stilt_coven` | Stilt-Coven Camp | Swamp Camp | SW | Rare | `(-148, 178)` | `3.1` | `26` |
| `sunken_mine` | Sunken Crystal Mine | Abandoned Mine | West | Rare | `(-234, 42)` | `8.0` | `24` |
| `west_tithe` | West Tithe Depot | SW Collection Point | Far SW | Uncommon | `(-228, 224)` | `5.5` | `22` |
| `arcane_collegium` | Arcane Collegium | Science Campus | South | Epic | `(22, 198)` | `6.5` | `34` |
| `aqueduct_cisterns` | Aqueduct Cisterns | Water Facility | SE-Central | Uncommon | `(114, 86)` | `6.0` | `28` |
| `alchemist_vault` | Alchemist Vault | Vaccine Labs | SE | Rare | `(186, 146)` | `6.5` | `24` |
| `leyline_forge` | Leyline Forge | Power Plant | S-Central | Rare | `(-56, 132)` | `7.0` | `24` |
| `cobalt_lagoon` | Cobalt Lagoon & South Relay | Lagoon / SE Uplink | Far SE | Rare | `(168, 232)` | `2.5` | `28` |

## 4. Arched Lantern Stone Bridges (Exact Spans & Deck Heights)
All 4 bridges use the modular `bridge_span.glb` (`24 m` span along local `+X`, `5.0 m` wide along local `Z`, deck height at ends `Y = 0.0`, gentle arch peak at center `Y = +1.35 m`, piers descending to `Y = -6.0 m`), placed flush between leveled bank abutments with matching `StaticBody3D` deck & parapet colliders:
1. **West Citadel Bridge:** Center `(-58, 7.8, 4)`, `yaw = 0°` (connects Crystal Quarry ↔ Grand Citadel West Gate)
2. **North Citadel Bridge:** Center `(-10, 9.2, -64)`, `yaw = 90°` (connects North Relay / Jungle Road ↔ Grand Citadel North Gate)
3. **East Citadel Bridge:** Center `(+62, 8.2, -12)`, `yaw = 0°` (connects Sanctuary Overlook ↔ Grand Citadel East Gate)
4. **South Collegium Bridge:** Center `(+66, 5.8, +104)`, `yaw = 35°` (connects Leyline Forge / Collegium ↔ Aqueduct Cisterns)

## 5. Five Ancient Waystone Extraction Gateways (`waystone_gateway.glb`)
Placed on dedicated leveled extraction pads (`flat_r = 10 m`):
1. `waystone_nw`: `(-44, 11.5, -228)` (North Gorge / Jungle rim)
2. `waystone_ne`: `(248, 10.0, -148)` (Eastern Falls cliffside)
3. `waystone_sw`: `(-244, 6.0, 166)` (Blightmire western ridge)
4. `waystone_se`: `(228, 3.0, 214)` (Cobalt Lagoon shoreline)
5. `waystone_center`: `(-68, 6.5, -68)` (High-risk Central Riverbank)

## 6. Quick-Warp Keys (`F1`–`F6`)
- `F1`: Sanctuary Overlook `(148, 9.5, -96)` (Default Spawn facing West toward Grand Citadel)
- `F2`: Grand Citadel Courtyard `(0, 10.0, 18)`
- `F3`: Gnarled Violet Jungle & Fallen Monolith Threshold `(-158, 11.0, -158)`
- `F4`: Waterfall Sanctum & Astral Signal Spire `(108, 10.5, -182)`
- `F5`: Blightmire & Stilt-Coven Camp `(-148, 3.1, 162)`
- `F6`: Arcane Collegium & Cobalt Lagoon `(46, 6.5, 188)`

## 7. Shared Stylized Painterly 3D Material Contract (`province_materials.gd`)
All modular `.glb` meshes in `game/province/assets/models/` use these exact material names so `province_materials.gd` wraps every surface in `province_surface.gdshader` (stylized painterly 3D PBR + rim + live `Tab` Circuit Reveal!) or `crystal_glow.gdshader`:
- `PM_AmethystStone` (`p_amethyst_stone.png`)
- `PM_CastleBrick` (`p_castle_brick.png`)
- `PM_TrimStone` (`p_trim_stone.png`)
- `PM_SlateRoof` (`p_slate_roof.png`)
- `PM_DarkWood` (`p_bark_wood.png`)
- `PM_PlankWood` (`p_plank_wood.png`)
- `PM_JungleFoliage` (`p_violet_foliage.png`, vertex wind sway)
- `PM_BogFoliage` (`p_bog_foliage.png`, vertex wind sway)
- `PM_Iron` (wrought iron `#221638`, metallic `0.55`, roughness `0.55`)
- `PM_Gold` (worn gold `#E8A828`, metallic `0.65`, roughness `0.42`, `preserve_amber = 1.0`)
- `PM_AmberGlow` (emissive warm window/lantern/brazier `#FFC828`, `emission = 2.0`, `preserve_amber = 1.0`, cast shadow OFF on `*Glow` meshes)
- `PM_Crystal` (`crystal_glow.gdshader` ice-cyan, cast shadow OFF on `*Glow`/`*Shards` meshes)
- `PM_ObsidianTech` (`p_obsidian_tech.png`, dark basalt metal that lights up with vivid phosphor-emerald circuit traces on `Tab` Reveal — used on the Fallen Monolith Wreck & Citadel Vault!)
- `PM_CircuitGlow` (emissive phosphor emerald-cyan `#68FFAE`, subtle at rest, surges brightly on `Tab` Reveal!)
