# Phase 7 Architectural & Spatial Redesign Spec (Astra 6.3 Lead)

> **Visual Reference:** [ref_v04_castle.png](file:///K:/Data/Code/Projects/1.44Floppy/docs/phase7_redesign/ref_v04_castle.png) (user-approved `v0.4-extraction-loop` mountainside Citadel).
> **Lead Asset Builder:** [build_v3.py](file:///K:/Data/Code/Projects/1.44Floppy/game/cozy_lab/tools/blender_v3/build_v3.py) (GPT-6.3 Astra, Blender 4.5 LTS).
> **Asset Retention Policy:** 100% of Version A (`game/diorama/`, `game/province/`) and Version B (`game/cozy_lab/assets/models_v2/`) models remain untouched. All new monumental Phase 7 models live in `game/cozy_lab/assets/models_v3/`.

---

## 1. Delivered Astra 6.3 Version 3 Architectural GLBs (`game/cozy_lab/assets/models_v3/`)

| File | Triangles | Budget | Cutaway / Named Mesh Groups | Role |
|---|---:|---:|---|---|
| `citadel_v3_exterior_facade.glb` | 22,375 | 38,000 | `Ext_Front`, `Ext_Rear`, `Ext_Roof` | Upscaled `3.5×` faithful `v0.4` Gothic facade, crescent-moon spires, clustered towers, amber lancet windows, open dark vaulted gatehouse mouth (`>= 10 m` clear width) |
| `citadel_v3_mountain_massif.glb` | 6,013 | 12,000 | `Massif_East`, `Massif_North`, `Massif_Crown` | Jagged purple-amethyst mountain cliffs enveloping flanks & crown (`32–48 m` peaks) with open portals at `F1 East` & `F2 North` |
| `citadel_v3_cavern_vestibule.glb` | 13,019 | 14,000 | `Cavern_Floor`, `Cavern_Walls`, `Cavern_Ceiling` | Dramatic amethyst-and-brazier mountain cavern threshold (`z_local = 0 .. -18`) climbing `0 → 2 m` into carved Gothic transition arches |
| `citadel_v3_interior_shell.glb` | 25,136 | 28,000 | `F1_Floor/Shell/Front/Columns/Vaulting/Hall/Barracks/Stair/East`, `F2_Floor/Shell/Front/Columns/Vaulting/Stacks/Secret/Stair/Postern`, `F3_Floor/Shell/Front/Columns/Vaulting/Chambers/Vault/Dais/Balcony`, `Roof_East`, `Roof_Postern`, `Roof_Dome` | Alive soaring 3-floor interior (`46 m × 36 m` per floor, `7 m / 7 m / 8.5 m` ceilings), spiral stairs, library stacks & ladders, roaring F1 hearth, domed F3 Oracle Sanctum + balcony |
| `sanctuary_compass_hearth_v3.glb` | 1,568 | 3,500 | `Hearth_Compass`, `Hearth_Lantern` | Spacious Sanctuary Plaza centerpiece: octagonal engraved moonlit-compass dais (`3.6 m` dia, `0.15 m` step) + warm crescent hearth lantern (`2.65 m` tall, `0` lights) |

**Total v3 Architecture:** `68,111` triangles, **0 embedded lights**, embedded `512×512` painterly PBR albedo + relief normal maps derived directly from `p_castle_brick`, `p_trim_stone`, `p_slate_roof`, `p_amethyst_stone`, and `p_plank_wood`.

---

## 2. Monumental Citadel World Placement & Local Coordinate Contract

### World Transform (`cozy_castle.gd`)
- **`CITADEL_ORIGIN`:** `Vector3(16.0, 2.0, -16.0)` (front gatehouse mouth sits directly at the top of the approach stairs on the `y = 2.0` Citadel terrace, facing **SW `-45°`** directly across the Moonlit Bridge & Sanctuary Overlook — matching `ref_v04_castle.png`!).
- **`CITADEL_YAW`:** `-PI * 0.25` (`-45.0°`, so `local +Z` points SW `(-0.7071, 0, +0.7071)` toward the Moonlit Bridge, `local -Z` goes NE `(+0.7071, 0, -0.7071)` deep into the mountain, and `local +X` points SE `(+0.7071, 0, +0.7071)`).
- **Helper transform:** Convert any world query `(x, y, z)` to Citadel-local via `var p := _inv_xf * Vector3(x, y, z)` (where `_xf = Transform3D(Basis(Vector3.UP, CITADEL_YAW), CITADEL_ORIGIN)`). Every wall, floor slab, spiral stair, cavern ramp, and room check is **100% axis-aligned in local space**!

### Exact Citadel-Local Floor, Ramp & Room Geometry (`y_world = 2.0 + y_local`)
| Zone | Local Bounds (`x`, `z`) | Local Elevation `y_local` | World Elevation `y_world` | Notes |
|---|---|---|---|---|
| **Gatehouse Entry & Cavern Vestibule** | `x ∈ [-6.2, +6.2]`, `z ∈ [0.0, -18.0]` | Ramp `0.0 → 2.0` (`y = 2.0 * (-z / 18.0)`) | `2.0 → 4.0` | Clear open arch (`>= 12 m` wide, `8.5 m` tall), lined with crystals & hanging braziers |
| **F1 Entry Ramp Down** | `x ∈ [-8.0, +8.0]`, `z ∈ [-18.0, -26.0]` | Ramp `2.0 → 0.0` (`y = 2.0 * (1.0 - (-z - 18.0) / 8.0)`) | `4.0 → 2.0` | Smoothly descends from cavern lip into Grand Hall |
| **F1 — Grand Hall & Barracks** | `x ∈ [-23.0, +23.0]`, `z ∈ [-54.0, -18.0]` | `0.0` (ceiling `7.0`) | `2.0` (ceiling `9.0`) | Central crimson runner + hearth at `(0, 0, -51)` (`r = 3.2 m` solid); Barracks partition at `x = -12` (open aisles); East Armory racks at `x = +20` |
| **F1 → F2 Spiral Staircase** | Center `(-16.0, -27.0)`, `r ∈ [0.8, 3.48]` | `0.0 → 7.0` (`270°` CCW from `+X` around `-Z` to `-X`/`+Z` landing) | `2.0 → 9.0` | Core column `r <= 0.94` solid; shaft opening in F2 slab `r = 3.5` |
| **F1 East Mountain Cavern Exit** | `x ∈ [+23.0, +44.0]`, `z ∈ [-33.5, -28.5]` | `0.0` | `2.0` | Exits mountain at world `(69.0, 2.0, -6.8)` → switchback path south to **`emerald_fen`**! |
| **F2 — Cathedral Grand Library** | `x ∈ [-23.0, +23.0]`, `z ∈ [-54.0, -18.0]` | `7.0` (ceiling `14.0`) | `9.0` (ceiling `16.0`) | 7 bookshelves along `z = -53.5` + 2 side stacks; front open arcade gallery at `z = -18` overlooking bridge; **Hidden Secret Vault** `x ∈ [13.0, 23.0], z ∈ [-30.0, -18.0]` (doorway `x ∈ [16.0, 19.0], z = -30.0`) |
| **F2 → F3 Spiral Staircase** | Center `(+16.0, -47.0)`, `r ∈ [0.8, 3.48]` | `7.0 → 14.0` (`270°` CCW) | `9.0 → 16.0` | Core column `r <= 0.94` solid; shaft opening in F3 slab `r = 3.5` |
| **F2 North Mountain Postern Exit** | `x ∈ [-44.0, -23.0]`, `z ∈ [-42.5, -37.5]` | `7.0` | `9.0` | Exits high mountain ridge at world `(13.2, 9.0, -75.4)` → panoramic mountain ramp/trail west to **`oracle_highlands`**! |
| **F3 — Domed Oracle Sanctum & Vault** | `x ∈ [-23.0, +23.0]`, `z ∈ [-54.0, -18.0]` | `14.0` (ceiling `22.5`) | `16.0` (ceiling `24.5`) | Central **Scrying Orb Dais** at `(0, 14.0, -38.0)` (mount `castle_scrying_orb_v2.glb` + Robed Oracles!); East/West study alcoves (`x = ±12..±23, z = -33..-18`); **Crimson-Roped Restricted Vault** `x ∈ [-23.0, -11.0], z ∈ [-54.0, -42.0]` (rope gap `x ∈ [-19.0, -15.0], z = -42.0`) |
| **F3 Cliff Overlook Balcony** | `x ∈ [-4.6, +4.6]`, `z ∈ [-18.0, -5.4]` | `14.0` | `16.0` | Cantilevered panoramic overlook staring straight across the Moonlit Bridge & Sanctuary! |

### Cutaway Rules (Isometric 2.5D & OTS)
- Outdoors (`floor == 0`): show full `Ext_Front`, `Ext_Rear`, `Ext_Roof`, `Massif_*`, `Cavern_*`.
- In Cavern (`floor == 0` inside `z_local ∈ [0, -18]`): hide `Cavern_Ceiling` and `Ext_Roof` in 2.5D Diorama mode (keep visible in First-Person!).
- On `F1`: hide `Ext_Roof`, `F2_*`, `F3_*`, `Roof_*`, `F1_Vaulting`.
- On `F2`: hide `Ext_Roof`, `F3_*`, `Roof_Dome`, `F2_Vaulting`.
- On `F3`: hide `Ext_Roof`, `Roof_Dome` (in 2.5D/OTS), keep `F3_Balcony` and `F3_Dais` visible.

---

## 3. Terrain Adaptation Contract (`cozy_layout.gd` & `cozy_regions.gd`)

1. **Expand Island Bounds to Cradle the NE Mountain Stronghold:**
   - Extend `cozy_layout.gd` island bounds cleanly on the NE side (e.g., `HALF = 84.0` or asymmetric/expanded island mask covering `x ∈ [-44, +80], z ∈ [-82, +44]` while keeping `sanctuary`, `root_hollow`, `waystone_cove`, `emerald_fen`, `briar_deep`, and `sunken_ruins` at their familiar coordinates — ZERO breaking changes to existing inner/south/west pockets!).
   - **Citadel Approach Terrace:** Level and widen the cobble landing from the Moonlit Bridge & stairs `(6.0, 2.0, -6.0)` smoothly NE to the Colossal Gatehouse Threshold `(16.0, 2.0, -16.0)` with warm framing lanterns (zero clutter in the center lane!).
   - **F1 East Cavern Exit Trail:** Connect the mountain tunnel mouth `(69.0, 2.0, -6.8)` via a walkable stone-and-pine trail sloping smoothly from `y = 2.0` → `y = 0.6` down to **`emerald_fen`** `(32.0, 0.6, 0.8)`!
   - **Relocate `oracle_highlands` Cleanly North-West of the Citadel Massif:** Because the upscaled `3.5×` Citadel occupies the NE mountain massif (`x ≈ 12..70, z ≈ -70..-12`), place **`oracle_highlands` (Starlit Moor & Oracle Terrace)** cleanly along the high northern ridge at **`center = (-10.0, -52.0)`** (`warp_pos = (-10.0, 3.0, -50.0)`, 2nd **Waystone Gateway** at `(-4.0, 3.0, -58.0)`, Standing Stones at `(-18.0, 3.0, -52.0)`), connected BOTH:
     - From **F2 North Postern Tunnel Exit `(13.2, 9.0, -75.4)`** via a gentle winding mountain-ridge descent ramp (`9.0 m → 3.0 m`, slope `<= 0.45`) into `oracle_highlands`, AND
     - From `briar_deep` / `root_hollow` along the existing western ridge trail!

---

## 4. Spacious, Centralized Sanctuary Hub Redesign (`cozy_sanctuary_hub.gd` & `cozy_regions.gd`)

### Diagnosed Clutter (Removed from Plaza Interior)
The old Sanctuary (`x = 4..16, z = 7..17`) jammed 3 workshops, 3 giant crystal clusters, 2 ruin walls, 5 trees, 2 camp lanterns, a pedestal lantern, a gnarled root, and 22 undergrowth props into an irregular `10 m` patch.

### New Centralized Moonlit Plaza Layout (`y = 0.40 m`, Flat Dry Cobblestone Court)
- **Plaza Center:** **`Vector3(12.2, 0.4, 16.2)`** — circular leveled stone plaza (`radius = 9.5 m`, `19.0 m` diameter!) with inlaid golden compass rings and clean stone curb, completely free of trees, roots, ruin walls, and crystals inside `R < 10.2 m`!
- **Central Focal Monument:** Mount **`sanctuary_compass_hearth_v3.glb`** at **`Vector3(12.2, 0.4, 16.2)`** (collision radius `1.85 m`, walkable all the way around, warm glowing focal anchor + Hearth audio source!).
- **Player Spawn / `sanctuary` Warp:** **`Vector3(12.2, 0.4, 20.0)`** facing North-NW (`yaw` toward the Compass Hearth, Moonlit Bridge & Colossal Citadel!).
- **Three Spacious Hub Workshops (`7.0 m` radius arc facing the central Compass Hearth — `>= 9.5 m` between stations!):**
  1. **Quartermaster & Satchel Tailor Stall:** **`Vector3(19.0, 0.4, 14.6)`** (East side, facing center `(12.2, 16.2)`)
  2. **Herbalist's Alchemy Cauldron:** **`Vector3(5.6, 0.4, 14.4)`** (West side, facing center `(12.2, 16.2)`)
  3. **Arcane Spell Lectern:** **`Vector3(12.2, 0.4, 23.2)`** (South arc, facing North through the Compass Hearth toward the Moonlit Bridge & Citadel!)
- **Clean Approach Lanes (Zero Obstacles):**
  - **North-West Avenue:** Plaza `(12.2, 16.2)` → Moonlit Bridge `(2.64, 5.99)` → Colossal Mountainside Citadel `(16.0, -16.0)`!
  - **West Lane:** Plaza → West Causeway `(3.3, 10.3)` → `waystone_cove`.
  - **East Lane:** Plaza → Fen Footbridge `(21.4, 10.0)` → `emerald_fen`.
  - **South Lane:** Plaza rim past Lectern → South trail toward `sunken_ruins`.
- **Perimeter Framing (`R >= 10.5 m` only):** Existing `tree_hero_v2`, `camp_lantern_v2`, and `crystal_formation_v2` frame the outer circle symmetrically without ever blocking sightlines or crowding workshops.

---

## 5. Visual Proof Plates (`docs/phase7_redesign/`)
- [01_citadel_exterior_vs_v04.png](file:///K:/Data/Code/Projects/1.44Floppy/docs/phase7_redesign/01_citadel_exterior_vs_v04.png) — Side-by-side comparison of `ref_v04_castle.png` vs. Astra's upscaled `3.5×` Mountainside Citadel (`hero.png`).
- [02_cavern_to_interior_cutaway.png](file:///K:/Data/Code/Projects/1.44Floppy/docs/phase7_redesign/02_cavern_to_interior_cutaway.png) — 5-panel interior proof: Cavern Entrance, Grand Hall, Cathedral Library, Domed Oracle Sanctum & 3-Floor Cutaway.
- [03_sanctuary_plaza_redesign.png](file:///K:/Data/Code/Projects/1.44Floppy/docs/phase7_redesign/03_sanctuary_plaza_redesign.png) — Overhead layout + eye-level view from the centralized Moonlit Compass Hearth looking straight across the Bridge up to the Colossal Citadel.
