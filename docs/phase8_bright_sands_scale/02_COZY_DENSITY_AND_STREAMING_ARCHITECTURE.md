# 1.44 Floppy: cozy density, sightlines and streaming at 1,600 m

How to dress the 1,600 m × 1,600 m Moonlit Basin so that it feels as close and warm as the 88 m original, within what an RTX 3070 Ti can draw.

This document gives the rules and the reasons. The data is in [`world_v8_poi_recipes.gd`](../../game/cozy_lab/world_v8/world_v8_poi_recipes.gd), and [`verify_world_v8_recipes.gd`](../../game/cozy_lab/world_v8/verify_world_v8_recipes.gd) checks it. Where the two differ, the code is right.

## Decide or fix these first

1. **The cartography and the terrain prototype describe different maps.** `world_v8_layout.gd` uses other biome names, hubs and waystones than [`01_COZY_BASIN_1600M_CARTOGRAPHY.md`](01_COZY_BASIN_1600M_CARTOGRAPHY.md). All 16 hubs are more than 40 m apart, from 50 m (Emerald Fen) to 1,360 m (Badlands). It has no harbor, crystal mines, badlands, abbey ruins, root-hollow or herbalist valley. These recipes follow the cartography. `LAYOUT_BIOMES` lends the prototype's biomes suitable scatter and pockets, but the 16 POIs only fit once one layout is chosen. **Recommendation: move the prototype's hubs and names to the cartography's.**
2. **GLBs loaded at runtime have no LODs.** Measured on 10 models loaded through `GLTFDocument`: zero LOD levels each. Without a fix, the dressing round Briarwood Deep is 24.3 M triangles. Section 4 has the fix.
3. **Six of the seven beacons are too small.** They were modelled at prop size, 4 to 7 m tall, where the cartography wants 24 to 90 m. Section 5 has the list.
4. **No enemy, companion or fauna model in `models_v4_pack` can animate yet.** None has a skeleton or an animation. Among creatures, only the three v2 goblins do. The spawn tables are ready; the rigs are not.
5. **Frame rate has not been measured.** Triangle and draw counts below are arithmetic on the GLB files. Nobody has seen this dressing rendered.

## 1. Eighteen times wider, just as close

Going from 88 m to 1,600 m multiplies each side by 18 and the area by 330. Stretching the old layout would put eighteen times the emptiness between two lanterns. So distances between small things do not grow at all. Only their number does.

| Stays as it was | Grows |
|---|---|
| Path width, prop size, doorway height | Number of pockets: 1,045 at the roadside, plus 16 POIs |
| Distance from any spot to a warm lamp: 35 m or less | Number of biomes: 16 |
| Gap between trees: 4 to 6 m | Length of a journey: about 8 minutes edge to edge, walking |
| Lights burning at once: 8 | Height of the beacons |

Density is set against Cozy Lab, the version that already feels right. It has about 24 trees and 175 low plants per 64 m chunk. Here the densest chunk has 85 trees, and the average, moors and badlands included, has 23 trees and 78 low plants. The v4 plants are about 1.4 times wider, so fewer of them cover the same ground.

What keeps the frame rate is that the player only ever has 25 of the 625 chunks loaded, and only the nearest 48 m of those in full detail.

## 2. The 35-meter cozy pocket rule

> No walkable spot is more than 35 m from an amber lamp. At a walk of 3.2 m/s, that is 11 seconds.

### How the rule holds without hand placement

Pockets stand on a honeycomb with 52 m between neighbours, and each is nudged by up to 4.9 m so that it does not look like a grid. The farthest point from three neighbours is 52 ÷ √3 + 4.9 = 34.9 m, so the rule holds by construction. Near a POI the roadside pocket steps aside and the POI's own lamps take over.

The verifier samples 71,053 spots on a 6 m grid. The farthest is 34.4 m from a lamp.

**Terrain breaks this if pockets are dropped.** On the cartography's terrain, 36 of the 1,045 pockets fall in water and 165 on slopes steeper than 31°. Another 20 sit on a road.

| What the placer does with a bad pocket | Dry, gentle ground left dark | Worst distance |
|---|---:|---:|
| Drops it | 5.4% | 139 m |
| Slides it up to 12 m to good ground | 0.7% | 51 m |
| **Slides it up to 24 m** | **0.6%** | **47 m** |

So the placer must slide pockets, not drop them. Ordinary scatter can still be dropped. The last 0.6% needs a hand-placed lamp.

### What a pocket is made of

A pocket is two or three props within 6 m of its anchor. Nothing tall grows within 7 m of the lamp.

| Pocket | Props | Reads as |
|---|---|---|
| `lantern_bench` | lantern, bench, fern | Sit down a moment |
| `signpost_nook` | lantern, signpost, mossy wall | You are on the way somewhere |
| `wayside_shrine` | cairn shrine, lantern, moonflowers | Someone prayed here |
| `camp_ring` | campfire, bench, crates | Someone slept here |
| `ivy_gate` | ivy lantern trellis, fern, glow fungi | Walk through |
| `fallen_guard` | lantern, broken pillar, headstones | This was once a hall |
| `last_lamp` | lantern, relic crate, glitch crystal | Go no farther unprepared |
| `goblin_toll` | goblin totem, lantern, loot cart | Somebody else's road |

Each biome picks from two to four kinds by weight (section 6). About 150 pockets fall within 14 m of a road. The cartography asks for about 235 road pockets, so the terrain should add its own road lamps too. It should leave out any lamp within 12 m of a pocket, or two will stand side by side.

### Warm light

- A lantern pool is amber `#ffb040`, 2.2 m up, reaching 9 m. Campfires, braziers and the hearth reach 9 to 12 m.
- Pools do not touch. The dark between them is what makes them warm.
- Teal soul-lamps and green ward pylons are not amber and never count toward the rule. They mean magic or danger, not home.
- **Proposal, not yet agreed: cold lamps in Farnight.** The cartography says the outer ring has "no lanterns but your own", which contradicts this rule. `starts_lit()` settles it: in tier 3 biomes the 377 roadside lamps stand unlit until a wizard lights them, and then they mark the way home. POI lamps always burn. This is a new mechanic and needs a yes. If the answer is no, Farnight's pockets should lose their lamps and the rule should cover tiers 1 and 2 only.

### Paths and sightlines

- **Curve every footpath** so that a stretch longer than about 40 m never shows its end. The next lamp should appear at the edge of view first, then the pocket round it.
- **Something to pass through about every 60 m**, or 19 seconds: a bridge, a leaning tree, a gap in a wall, a trellis.
- **Close the view at about 80 m.** On bare ground the median sightline is 72 m, and 58% are 80 m or less. The target once trees and walls stand is 90%. This has not been measured with the dressing in place.
- **Break the rule on purpose six times.** The cartography's six earned views stay open, and no canopy is planted across them.
- **Leave a gap in the canopy toward a beacon** in every road pocket.

### Canopy in layers

| Layer | Height | Where | Job |
|---|---|---|---|
| Frame | 5 to 9 m, hero tree or twilight oak | 7 to 12 m from the lamp, to either side of the path | Arches over the view |
| Wall | Oak, willow or pine by biome | 12 to 40 m | Closes the pocket |
| Floor | Ferns, reeds, fungi | 3 to 20 m, thickest at the wall | Hides where the trees meet the ground |
| Far edge | One-surface silhouettes | 48 to 120 m | Depth, dark against the mist |

Scatter gathers into thickets and glades about 40 m across, so the wall has gaps without anyone placing them.

### Sound and fireflies

Every POI names a sound bed and a firefly count in the registry.

| Zone | Reach | Rule |
|---|---|---|
| POI bed | Radius of the POI, fading over the next 20 m | One bed at a time, 2 s crossfade |
| Lamp or fire crackle | 6 m | Nearest two only |
| Fireflies at a POI | Inside its radius | 4 (Sector-Zero) to 34 (Emerald Fen) |
| Fireflies at a pocket | 8 m | 4 to 6, nearest three pockets only; none in tier 3 until the lamp is lit |

Fewer fireflies and a quieter bed are the first sign that a place is dangerous, before any enemy shows.

## 3. Budgets per 64 m chunk

The verifier counts all 625 chunks against these.

| MultiMesh layer | Budget | Most found | Mean | In the world | Least gap |
|---|---:|---:|---:|---:|---|
| Trees (`canopy`) | 88 | 85 | 22.6 | 14,109 | 4.3 to 6 m |
| Undergrowth | 220 | 184 | 77.5 | 48,419 | 2 to 2.3 m |
| Rocks and ruins | 24 | 21 | 7.4 | 4,653 | 6 to 8 m |
| Flowers and fungi | 64 | 58 | 22.8 | 14,223 | 2.4 to 3.2 m |
| Forage (interactive) | 4 | 4 | 2.1 | 1,285 | 9 m |
| Lantern pockets | 4 | within budget | 1.67 | 1,045 | about 42 m |

Forage plants are real pickups. They are counted here but must not be baked into a MultiMesh as decoration.

### Spacing by biome

Lattice cell and least gap in metres. A smaller cell is denser.

| Biome | Canopy cell / gap | Undergrowth cell / gap | Rocks cell / gap | Flowers cell / gap |
|---|---|---|---|---|
| `sanctuary` | 9.12 / 5.1 | 4.96 / 2.25 | 26 / 8 | 10.56 / 3.2 |
| `citadel` | 9.12 / 4.67 | 5.27 / 2.25 | 18 / 6 | 11.44 / 3.2 |
| `root_hollow` | 7.22 / 4.25 | 4.34 / 1.95 | 22 / 8 | 8.36 / 2.8 |
| `waystone_cove` | 8.36 / 4.67 | 4.96 / 2.25 | 20 / 8 | 10.56 / 3.2 |
| `emerald_fen` | 8.36 / 4.67 | 4.34 / 2.1 | 24 / 8 | 8.8 / 2.8 |
| `oracle_highlands` | 11.4 / 5.1 | 5.89 / 2.25 | 17 / 7 | 7.92 / 2.4 |
| `briar_deep` | 6.69 / 4.25 | 4.22 / 1.95 | 20 / 8 | 9.68 / 3.2 |
| `sunken_ruins` | 9.5 / 5.1 | 5.27 / 2.25 | 17 / 7 | 10.56 / 3.2 |
| `windmill_terrace` | 12.92 / 5.95 | 4.96 / 2.25 | 22 / 8 | 8.8 / 2.8 |
| `crystal_mines` | 9.88 / 5.1 | 6.2 / 2.25 | 14 / 6 | 10.56 / 3.2 |
| `lantern_harbor` | 9.88 / 5.1 | 4.96 / 2.25 | 20 / 8 | 11.44 / 3.2 |
| `observatory_ridge` | 10.64 / 5.1 | 6.82 / 2.25 | 16 / 6.5 | 7.92 / 2.4 |
| `sunken_crypts` | 8.74 / 5.1 | 4.96 / 2.25 | 15 / 6 | 9.68 / 3.2 |
| `herbalist_valley` | 9.12 / 5.1 | 4.65 / 2.1 | 24 / 8 | 8.36 / 2.8 |
| `floppy_badlands` | 14.44 / 5.95 | 7.44 / 2.25 | 15 / 6.5 | 14.08 / 3.2 |
| `sector_zero_rift` | 11.4 / 5.52 | 7.44 / 2.25 | 14 / 6 | 13.2 / 3.2 |

Placement uses one lattice laid over the whole world, not one per chunk. Each item moves by at most half of (cell − gap), so the gap holds across chunk seams, and a chunk comes out the same whichever way the player arrives. A chunk takes about 3 ms in GDScript on this PC. Make at most one per frame, or use a worker thread.

### Eight lights

`cozy_regions.gd` lends 10 lights to nearby lamps, two of them with shadows. Here it is 8 with none.

1. Keep a list of lamps for the loaded chunks. Twice a second, sort it by distance to the player.
2. Lend the 8 lights to the nearest 8 lit lamps. Give each a head start of 3 m, so that two lamps at equal distance do not flicker between them.
3. Fade a light out over 0.4 s before it moves and in over 0.4 s after. Never move it while lit.
4. Every other lamp keeps its glowing glass and a soft additive disc on the ground. From 20 m away this should pass for a light.
5. The moon is the only light that casts shadows. The wizard's own light is outside the 8.

Three POIs have more than seven lamps: the Breach (10), the Crypts (8) and the Badlands (8). At the Breach, two will always be glow only.

## 4. Three tiers

| Tier | From the eye | Drawn as | Shadows |
|---|---|---|---|
| **1. Hero** | 0 to 48 m | Full materials. Full mesh to 8 m, then half the triangles. One MultiMesh per asset per **32 m** cell. Flowers stop at 32 m | Moon only |
| **2. Silhouette** | 48 to 120 m | One surface, one material, 22% of the triangles. Trees, large rocks and POI props only. One MultiMesh per asset per 64 m chunk | None |
| **3. Beacon** | 120 m to the horizon | One distant terrain mesh, the seven landmarks and their lit windows. Always loaded | None |

- **Why 120 m.** The window is 5 × 5 chunks, so its nearest edge is 128 m away, or 122 m with the streamer's 6 m of hold. Every fade must be over before that edge, or chunks will pop in.
- **Why 5 × 5.** `WORLD_ARCHITECTURE_PRINCIPLES.md` says 4 × 4. An even window has no middle chunk, so its near edge can be only 64 m away. The prototype already uses 5 × 5.
- **Why 32 m cells.** A MultiMesh has one LOD for all its copies. In a 64 m batch, one near tree would keep every tree in the chunk at full detail.
- **Crossfade** over 8 m with dithering on both sides of each boundary.
- **Check when building:** I believe Godot measures visibility range to the middle of the batch's bounds, not to its nearest copy. If so, add 23 m for a 32 m cell and 45 m for a 64 m chunk to each range. The 64 m case would then pass the 122 m edge, so silhouettes would need 32 m cells too. I have not tested this.

### Making the LODs

Build them once at load, for each mesh:

```gdscript
var importer := ImporterMesh.from_mesh(mesh)
importer.generate_lods(60.0, 25.0, [])
var with_lods := importer.get_mesh()
```

This gives usable chains on the real assets:

| Model | Triangles, full to coarsest |
|---|---|
| Twilight oak | 3,947 → 1,494 → 746 → 320 → 160 |
| Moor pine | 3,251 → 901 → 671 |
| Marsh willow | 4,586 → 1,826 → 632 |
| Hero tree | 5,878 → 2,938 → 1,228 |
| Woodland fern | 3,674 → 1,810 → 468 |
| Glow fungi | 5,288 → 2,620 → 1,191 |
| Camp lantern | 1,002 → 500 → 150 |
| Citadel facade | 22,375 → 9,260 → 3,441 |

Save the result to `user://` or bake it at build time, so players do not pay for it at every start.

Two more savings at load:

- **Join surfaces that share a material.** The v4 pack had 2,506 surfaces but only 1,574 materials when I counted.
- **Share textures.** 186 of the GLBs embed 1,053 images, of which 419 are different.

### What it costs

Dressing only, over the whole 5 × 5 window round each hub. No terrain, units, effects or shadow passes. "On screen" assumes 35% of the window is in view.

| Hub | Triangles, no LODs | Triangles, three tiers | On screen | Draws | Draws, surfaces joined |
|---|---:|---:|---:|---:|---:|
| `sanctuary` | 14.41 M | 1.23 M | 0.43 M | 244 | 216 |
| `citadel` | 11.18 M | 0.70 M | 0.25 M | 191 | 182 |
| `root_hollow` | 19.34 M | 2.43 M | 0.85 M | 231 | 211 |
| `waystone_cove` | 14.89 M | 1.44 M | 0.50 M | 304 | 253 |
| `emerald_fen` | 20.16 M | 1.97 M | 0.69 M | 291 | 244 |
| `oracle_highlands` | 15.00 M | 1.00 M | 0.35 M | 157 | 154 |
| `briar_deep` | 24.26 M | 2.38 M | 0.83 M | 311 | 294 |
| `sunken_ruins` | 13.21 M | 1.17 M | 0.41 M | 274 | 240 |
| `windmill_terrace` | 15.56 M | 1.36 M | 0.48 M | 254 | 237 |
| `crystal_mines` | 9.84 M | 0.93 M | 0.33 M | 265 | 244 |
| `lantern_harbor` | 12.33 M | 1.14 M | 0.40 M | 312 | 249 |
| `observatory_ridge` | 12.60 M | 0.92 M | 0.32 M | 233 | 224 |
| `sunken_crypts` | 15.53 M | 1.47 M | 0.52 M | 282 | 248 |
| `herbalist_valley` | 20.05 M | 1.51 M | 0.53 M | 263 | 238 |
| `floppy_badlands` | 6.52 M | 0.71 M | 0.25 M | 364 | 285 |
| `sector_zero_rift` | 5.96 M | 0.62 M | 0.22 M | 377 | 294 |

For scale, Cozy Lab was captured on the RTX 3070 Ti at 1080p at a median of 4.68 ms, with 382 draws, 1.15 M primitives and 10 lights. The worst case here is 0.85 M triangles on screen and 294 draws for the dressing alone. That leaves room, but terrain, shadows and enemies are not in it. **Capture Root-Hollow and Briarwood Deep first**: with the tiers in place they draw the most triangles, almost level with each other.

Cut in this order if a capture runs over 16.6 ms at the target resolution:

1. Flowers from 32 m to 24 m.
2. Undergrowth from 48 m to 36 m.
3. Tree shadows beyond 30 m.
4. Hero tier from 48 m to 40 m.

Lamps, pockets and the canopy near the path are cut last. They are the cozy part.

## 5. Beacons

A beacon has to be 24 pixels tall on a 1080-line screen at a 62° field of view to read as a shape.

| Beacon | Model | Wanted | Model reads to | At full size reads to |
|---|---:|---:|---:|---:|
| Citadel Facade | 61.5 m | 62 m | 2,304 m | 2,303 m |
| Crown Watch | 6.3 m | 24 m | 237 m | 899 m |
| Windmill Ridge | 7.2 m | 24 m | 268 m | 899 m |
| Lunar Arch | 5.8 m | 38 m | 216 m | 1,423 m |
| Sector-Zero Monolith | 6.4 m | 90 m | 240 m | 3,370 m |
| Observatory Dome | 4.4 m | 28 m | 164 m | 1,048 m |
| Harbor Light | 5.3 m | 40 m | 200 m | 1,498 m |

**Only the Citadel works today.** Scaling the others up by 3 to 14 times would give them giant doors and bricks. They need hero-scale models: a low-detail tall body, with the existing model as the door or lamp room at its foot. Until then a scaled copy will do beyond 120 m, where nobody can see the doors.

The Observatory Dome and Crown Watch use stand-ins (`bldg_shrine_gazebo`, `bldg_watchtower_ruin`), because the pack has no model of either.

Every beacon keeps one warm or coloured light that ignores the mist, so it still reads when its body has faded.

## 6. What dresses each biome

Coordinates are metres, +X east and +Z south. Names leave off `_v2`, `_v3` and `_v4`. Numbers in brackets are weights.

| POI | Biome | Hub | Radius | Tier | Nearest POI | Props | Lamps |
|---|---|---|---:|---:|---:|---:|---:|
| `sanctuary_plaza` | `sanctuary` | (60, 80) | 34 m | 1 | 192 m | 29 | 5 |
| `citadel_approach` | `citadel` | (108, -106) | 60 m | 2 | 192 m | 21 | 6 |
| `whispering_roots` | `root_hollow` | (-130, -90) | 32 m | 2 | 209 m | 17 | 3 |
| `cove_harbor` | `waystone_cove` | (-150, 118) | 36 m | 1 | 209 m | 17 | 4 |
| `fen_glade` | `emerald_fen` | (320, 120) | 36 m | 1 | 263 m | 17 | 3 |
| `oracle_stones` | `oracle_highlands` | (-110, -400) | 34 m | 2 | 311 m | 17 | 4 |
| `goblin_fort` | `briar_deep` | (-390, -150) | 44 m | 2 | 267 m | 23 | 3 |
| `moonfall_abbey` | `sunken_ruins` | (-140, 350) | 40 m | 2 | 232 m | 19 | 4 |
| `windmill_green` | `windmill_terrace` | (640, 40) | 42 m | 1 | 330 m | 18 | 2 |
| `crystal_cavern_mouth` | `crystal_mines` | (-560, -510) | 44 m | 3 | 398 m | 22 | 5 |
| `lantern_harbor` | `lantern_harbor` | (80, 630) | 46 m | 1 | 356 m | 21 | 3 |
| `starlit_observatory` | `observatory_ridge` | (110, -670) | 40 m | 2 | 348 m | 19 | 7 |
| `moonfall_crypts` | `sunken_crypts` | (-450, 560) | 44 m | 3 | 374 m | 24 | 8 |
| `herbalist_village` | `herbalist_valley` | (480, 470) | 46 m | 1 | 385 m | 26 | 5 |
| `floppy_badlands` | `floppy_badlands` | (-670, 130) | 44 m | 3 | 396 m | 21 | 8 |
| `sector_zero_breach` | `sector_zero_rift` | (560, -520) | 46 m | 3 | 474 m | 23 | 10 |

The least distance allowed between two POIs is 150 m.

| Biome | POI blueprint (props) | Scatter: canopy / rocks / undergrowth / flowers / forage | Roadside pockets (weight) |
|---|---|---|---|
| `sanctuary` | **Sanctuary Plaza** `sanctuary_plaza`: sanctuary_compass_hearth, statue_three_wizards, statue_owl_fountain, sanctuary_tailor_stall, sanctuary_alchemy_cauldron, sanctuary_spell_lectern, sanctuary_well, sanctuary_notice_board, sanctuary_potion_rack, sanctuary_supply_wagon, kit_market_clutter_cluster, sanctuary_wood_bench ×2, camp_lantern ×3, bldg_shrine_gazebo, bldg_wayfarer_tent, kit_ivy_lantern_trellis, kit_sanctuary_arch_gate, garden_raised_herb_bed, veh_broomstick_rack, sanctuary_signpost, tree_hero, tree_twilight_oak ×2, kit_mossy_stone_wall ×2, kit_gothic_fence | tree_twilight_oak (3) + tree_hero (1) / kit_stepping_stones_boulders / flora_woodland_fern_shrub / flora_glow_fungi_cluster / forage_herb_flower (2) + forage_berry_bush (1) | lantern_bench 3, signpost_nook 1, ivy_gate 2 |
| `citadel` | **Mountainside Citadel Approach** `citadel_approach`: citadel_brazier_stand ×2, statue_gargoyle_perch ×2, castle_banner, statue_lunar_sundial, sanctuary_notice_board, kit_gothic_fence ×2, camp_lantern ×3, sanctuary_wood_bench, mtn_stone_cairn_shrine, ruin_stone_obelisk, mtn_twisted_cypress ×2, tree_moor_pine ×2, kit_mossy_stone_wall, sanctuary_supply_wagon Backdrop: citadel_v3_exterior_facade, citadel_v3_mountain_massif | tree_moor_pine (3) + mtn_twisted_cypress (1) / kit_stepping_stones_boulders (2) + mtn_crystal_spire_crag (1) / flora_woodland_fern_shrub / mtn_moonflower_clump / forage_herb_flower | wayside_shrine 2, lantern_bench 2, signpost_nook 1 |
| `root_hollow` | **Whispering Root-Hollow** `whispering_roots`: tree_hero ×2, briar_gnarled_stump, flora_glow_fungi_cluster ×2, goblin_burrow, goblin_burrow_door, camp_lantern ×2, sanctuary_signpost, wild_campfire_ring, tree_twilight_oak ×3, flora_woodland_fern_shrub ×2, goblin_totem_pole | tree_twilight_oak (3) + tree_hero (1) / briar_gnarled_stump (2) + kit_stepping_stones_boulders (1) / flora_woodland_fern_shrub / flora_glow_fungi_cluster / forage_mushroom (3) + forage_berry_bush (1) | ivy_gate 2, goblin_toll 1, lantern_bench 1 |
| `waystone_cove` | **Waystone Cove Harbor** `cove_harbor`: ruin_arch, cove_fishing_shrine, fen_wooden_dock, cove_wizard_rowboat, cove_floating_buoy, camp_lantern ×3, sanctuary_wood_bench, kit_stepping_stones_boulders, cove_sunken_ship_rib, tree_marsh_willow ×2, kit_market_clutter_cluster, flora_fen_reeds_lilies, mtn_stone_cairn_shrine, kit_mossy_stone_wall | tree_marsh_willow (3) + tree_twilight_oak (1) / kit_stepping_stones_boulders (3) + crystal_formation (1) / flora_woodland_fern_shrub (1) + flora_fen_reeds_lilies (2) / flora_glow_fungi_cluster / forage_herb_flower (1) + forage_mushroom (1) | lantern_bench 2, signpost_nook 1, wayside_shrine 1 |
| `emerald_fen` | **Emerald Fen Glade** `fen_glade`: outpost_shack, garden_herb_drying_rack, garden_raised_herb_bed, garden_wheelbarrow_kit, camp_lantern ×2, fen_wooden_dock, flora_fen_reeds_lilies ×2, tree_marsh_willow ×3, sanctuary_signpost, cove_waterwheel_mill, garden_bee_skep_hive, kit_ivy_lantern_trellis, sanctuary_wood_bench | tree_marsh_willow (4) + tree_twilight_oak (1) / kit_stepping_stones_boulders (1) + briar_gnarled_stump (1) / flora_fen_reeds_lilies (3) + flora_woodland_fern_shrub (2) / flora_glow_fungi_cluster / forage_herb_flower (3) + forage_mushroom (1) | ivy_gate 2, lantern_bench 2, camp_ring 1 |
| `oracle_highlands` | **Starlit Moor Stone Circle** `oracle_stones`: ruin_stone_obelisk ×4, ruin_broken_pillar, ruin_arch, statue_lunar_sundial, sanctuary_wood_bench, camp_lantern ×3, mtn_moonflower_clump ×2, mtn_stone_cairn_shrine, tree_moor_pine ×2, bldg_watchtower_ruin | tree_moor_pine / kit_stepping_stones_boulders (3) + ruin_stone_obelisk (1) / flora_woodland_fern_shrub / mtn_moonflower_clump / forage_herb_flower | wayside_shrine 3, lantern_bench 1, camp_ring 1 |
| `briar_deep` | **Goblin Hollow Fort** `goblin_fort`: goblin_stew_cauldron, bldg_goblin_scrap_hut ×3, goblin_totem_pole, goblin_loot_cart, goblin_burrow_door, goblin_burrow, camp_lantern ×2, goblin_scrap_barricade ×5, goblin_snare_trap ×2, briar_gnarled_stump, tree_hero ×2, tree_twilight_oak ×2, bldg_watchtower_ruin | tree_twilight_oak (4) + tree_hero (1) / briar_gnarled_stump (3) + kit_stepping_stones_boulders (1) / flora_woodland_fern_shrub / flora_glow_fungi_cluster / forage_berry_bush (3) + forage_mushroom (1) | goblin_toll 3, camp_ring 1, lantern_bench 1 |
| `sunken_ruins` | **Moonfall Abbey Ruins** `moonfall_abbey`: crypt_bell_archway, ruin_arch ×2, ruin_broken_pillar ×3, statue_sunken_guardian, camp_lantern ×3, crypt_iron_candelabra, crypt_headstone_cluster ×2, hacker_glitch_crystal, flora_glow_fungi_cluster, tree_marsh_willow, tree_twilight_oak, kit_mossy_stone_wall, sanctuary_wood_bench | tree_marsh_willow (2) + tree_twilight_oak (2) / ruin_broken_pillar (3) + kit_stepping_stones_boulders (1) + crypt_headstone_cluster (1) / flora_woodland_fern_shrub (2) + flora_fen_reeds_lilies (1) / flora_glow_fungi_cluster / forage_mushroom (1) + forage_herb_flower (1) | fallen_guard 3, wayside_shrine 1, lantern_bench 1 |
| `windmill_terrace` | **Windmill Terrace** `windmill_green`: landmark_windmill_tower, bldg_herbalist_cottage, sanctuary_supply_wagon, kit_market_clutter_cluster, sanctuary_well, camp_lantern ×2, sanctuary_wood_bench, kit_mossy_stone_wall ×2, garden_wheelbarrow_kit, garden_bee_skep_hive, veh_wizard_caravan, veh_pack_mule, sanctuary_signpost, tree_twilight_oak ×2, tree_moor_pine | tree_twilight_oak (2) + tree_moor_pine (1) / kit_stepping_stones_boulders / flora_woodland_fern_shrub / mtn_moonflower_clump / forage_herb_flower (2) + forage_berry_bush (2) | lantern_bench 2, signpost_nook 2, camp_ring 1 |
| `crystal_mines` | **Crystal Cavern Mouth** `crystal_cavern_mouth`: cavern_crystal_arch, cavern_mine_cart ×2, cavern_suspended_cage ×2, camp_lantern ×4, cavern_stalagmite_spire ×2, mtn_crystal_spire_crag ×2, crystal_formation ×2, veh_crystal_sled, outpost_shack, wild_campfire_ring, landmark_crystal_geyser, tree_aether_crystal ×2, cavern_treasure_pile | tree_aether_crystal (2) + tree_moor_pine (2) / mtn_crystal_spire_crag (3) + crystal_formation (4) + cavern_stalagmite_spire (1) / flora_woodland_fern_shrub / flora_glow_fungi_cluster / forage_mushroom | camp_ring 2, wayside_shrine 1, last_lamp 1 |
| `lantern_harbor` | **Lantern Harbor** `lantern_harbor`: cove_fishing_shrine, bldg_herbalist_cottage, bldg_wayfarer_tent, fen_wooden_dock, cove_wizard_rowboat, cove_floating_buoy, kit_market_clutter_cluster ×2, sanctuary_supply_wagon, camp_lantern ×3, sanctuary_notice_board, sanctuary_wood_bench, cove_waterwheel_mill, cove_lighthouse_beacon, tree_marsh_willow ×2, kit_mossy_stone_wall, veh_aether_skiff, sanctuary_signpost | tree_marsh_willow (2) + tree_twilight_oak (1) / kit_stepping_stones_boulders / flora_fen_reeds_lilies (2) + flora_woodland_fern_shrub (1) / flora_glow_fungi_cluster / forage_herb_flower (1) + forage_berry_bush (1) | lantern_bench 3, signpost_nook 1, ivy_gate 1 |
| `observatory_ridge` | **Starlit Observatory** `starlit_observatory`: mtn_observatory_telescope, bldg_shrine_gazebo, citadel_orrery, citadel_brazier_stand ×2, sanctuary_wood_bench, camp_lantern ×3, statue_lunar_sundial, wild_campfire_ring, bldg_wayfarer_tent, mtn_stone_cairn_shrine, mtn_moonflower_clump ×2, mtn_twisted_cypress ×2, tree_moor_pine, mtn_crystal_spire_crag | tree_moor_pine (3) + mtn_twisted_cypress (2) / mtn_crystal_spire_crag (1) + kit_stepping_stones_boulders (2) / flora_woodland_fern_shrub / mtn_moonflower_clump / forage_herb_flower | wayside_shrine 3, camp_ring 1 |
| `sunken_crypts` | **Moonfall Crypts** `moonfall_crypts`: crypt_gothic_mausoleum ×3, crypt_sarcophagus ×2, crypt_headstone_cluster ×4, crypt_soul_lantern_post ×3, crypt_iron_candelabra, camp_lantern ×4, crypt_bell_archway, kit_gothic_fence ×3, tree_marsh_willow ×2, statue_sunken_guardian | tree_marsh_willow (3) + tree_twilight_oak (1) / crypt_headstone_cluster (4) + ruin_broken_pillar (1) + briar_gnarled_stump (1) / flora_woodland_fern_shrub (2) + flora_fen_reeds_lilies (1) / flora_glow_fungi_cluster / forage_mushroom | fallen_guard 3, wayside_shrine 1 |
| `herbalist_valley` | **Herbalist Village** `herbalist_village`: sanctuary_well, bldg_herbalist_cottage ×3, outpost_shack, sanctuary_alchemy_cauldron, garden_alembic_still, garden_glass_terrarium, garden_raised_herb_bed ×2, garden_herb_drying_rack, garden_wheelbarrow_kit, garden_bee_skep_hive ×2, camp_lantern ×4, sanctuary_potion_rack, sanctuary_wood_bench, kit_ivy_lantern_trellis, kit_mossy_stone_wall ×2, tree_twilight_oak ×2, tree_hero | tree_twilight_oak (4) + tree_hero (1) / kit_stepping_stones_boulders / flora_woodland_fern_shrub / flora_glow_fungi_cluster (1) + mtn_moonflower_clump (1) / forage_herb_flower (3) + forage_berry_bush (2) + forage_mushroom (1) | ivy_gate 2, lantern_bench 2, signpost_nook 1 |
| `floppy_badlands` | **Ancient Floppy Badlands** `floppy_badlands`: hacker_floppy_monolith ×3, hacker_data_shrine, hacker_terminal_lectern, hacker_relic_crate ×2, hacker_ward_pylon ×3, landmark_floating_obelisk, camp_lantern ×3, wild_campfire_ring, bldg_wayfarer_tent, mtn_stone_cairn_shrine, ruin_broken_pillar, hacker_glitch_crystal, tree_aether_crystal, veh_crystal_sled | tree_aether_crystal (1) + tree_moor_pine (1) / kit_stepping_stones_boulders (3) + ruin_broken_pillar (2) + hacker_glitch_crystal (1) / flora_woodland_fern_shrub / mtn_moonflower_clump / forage_herb_flower | last_lamp 2, camp_ring 1, wayside_shrine 1 |
| `sector_zero_rift` | **Sector-Zero Breach** `sector_zero_breach`: vfx_hacker_ascii_rift, hacker_ward_pylon ×3, hacker_data_shrine, hacker_terminal_lectern, hacker_floppy_monolith ×2, hacker_glitch_crystal ×3, hacker_relic_crate, wild_campfire_ring, bldg_wayfarer_tent, camp_lantern ×4, sanctuary_wood_bench, mtn_stone_cairn_shrine, tree_aether_crystal ×2, ruin_broken_pillar | tree_aether_crystal (3) + tree_moor_pine (1) / hacker_glitch_crystal (3) + mtn_crystal_spire_crag (2) + ruin_stone_obelisk (1) / flora_woodland_fern_shrub / flora_glow_fungi_cluster / forage_mushroom | last_lamp 3, camp_ring 1 |

Each of the six waystones gets `WAYSTONE_PAD`: the gateway, a rune ring, two lanterns and a signpost. `landmark_waystone_tier2` replaces the gateway once it is upgraded. No other `waystone_gateway` stands anywhere, because it would read as a way out. Roads cross water and drops on `SPANS`: a stone bridge, a dock, a rope bridge or a rune bridge.

## 7. Who lives where

Distances are metres from the hub, so enemies stay out of the POI's lit core unless the place is theirs.

| Biome | Tier | Hostile (count, metres from hub) | Boss | Friends, neutrals and fauna | Interior set | Prize |
|---|---|---|---|---|---|---|
| `sanctuary` | 1 | — | — | npc_tailor_quartermaster ×1 (12–18), npc_alchemist_elder ×1 (10–18), comp_wizard_cat ×1 (6–24), wizard_herbalist ×1 (8–20), wizard_astromancer ×1 (8–20) | tavern_round_table, tavern_stone_hearth, tavern_keg_bar, tavern_bunk_cot, tavern_rug_cushion_set, clutter_tea_service, clutter_bard_instruments, tower_outfit_wardrobe | relic_potion_trio |
| `citadel` | 2 | enemy_library_sentinel ×2 (40–90), enemy_oracle_inquisitor ×1 (50–110), enemy_grimoire_mimic ×2 (40–100) | boss_astral_archon ×1 (60–120) | oracle_warden ×4 (12–46), oracle_scholar ×2 (12–36) | citadel_v3_interior_shell, citadel_v3_cavern_vestibule, castle_mountain_envelope, castle_rock_interior, castle_balcony_overhang, castle_cliff_turret, castle_bookshelf, castle_chandelier, castle_reliquary_chest, castle_scrying_orb, citadel_alchemy_desk, citadel_orrery, citadel_tapestry_frame, citadel_throne_chair, citadel_weapon_rack, clutter_book_stacks, clutter_map_table, tower_spiral_stair_mod, tower_stained_glass_arch | relic_astral_grimoire |
| `root_hollow` | 2 | goblin_scavenger ×3 (18–75), goblin_thief ×1 (20–80) | — | comp_sporeling_sprite ×3 (10–60), fauna_moon_owl ×1 (14–60) | clutter_crystal_scales | wizard_hat_relic |
| `waystone_cove` | 1 | goblin_scavenger ×2 (30–70), enemy_fen_stalker ×1 (36–72) | — | fauna_fen_glow_toad ×2 (14–50) | — | — |
| `emerald_fen` | 1 | monster_fen_slime_king ×1 (50–110), enemy_fen_stalker ×2 (45–110) | — | fauna_fen_glow_toad ×4 (14–80), fauna_lunar_moth ×2 (12–60) | tower_alchemy_hearth | wizard_staff_aetherite |
| `oracle_highlands` | 2 | skeleton_sentinel ×3 (30–105), enemy_syntax_gargoyle ×1 (40–110) | — | oracle_warden ×1 (12–40), fauna_lantern_stag ×1 (30–100) | — | — |
| `briar_deep` | 2 | goblin_aggressive ×3 (14–120), goblin_tinkerer ×1 (12–60), enemy_goblin_shaman ×1 (14–70), enemy_goblin_bomber ×1 (20–100), enemy_goblin_trapper ×1 (30–125), enemy_goblin_rat_rider ×1 (40–130), enemy_goblin_brute ×1 (14–60), enemy_briar_treant ×1 (70–132) | enemy_goblin_king ×1 (8–30), boss_goblin_scrap_walker ×1 (60–130) | — | — | relic_fractured_crown |
| `sunken_ruins` | 2 | skeleton_sentinel ×3 (24–100), enemy_bit_crawler ×2 (40–105), monster_moss_golem ×1 (50–105) | boss_fen_bog_titan ×1 (60–108) | wisp_lantern_familiar ×2 (12–60) | — | — |
| `windmill_terrace` | 1 | goblin_scavenger ×2 (45–115), goblin_thief ×1 (45–115) | — | fauna_moon_owl ×1 (20–80) | tavern_moon_clock | — |
| `crystal_mines` | 3 | enemy_crystal_basilisk ×2 (40–120), monster_mimic_chest ×1 (16–40), enemy_checksum_mimic ×1 (30–90), enemy_hex_hound ×3 (50–122) | boss_amethyst_wyrm ×1 (60–120) | — | tower_enchanting_anvil | relic_voidglass_focus_stand |
| `lantern_harbor` | 1 | goblin_thief ×2 (50–105), enemy_fen_stalker ×1 (60–108) | — | fauna_moon_owl ×1 (20–80) | — | — |
| `observatory_ridge` | 2 | skeleton_sentinel ×2 (30–100), enemy_oracle_inquisitor ×1 (40–105), enemy_syntax_gargoyle ×2 (36–108) | — | fauna_lunar_moth ×2 (12–50) | clutter_arcane_hourglass, tower_familiar_corner | relic_sector_zero_astrolabe |
| `sunken_crypts` | 3 | skeleton_sentinel ×5 (20–110), enemy_cipher_shade ×2 (40–112), monster_glitch_wraith ×1 (50–112) | enemy_moonfall_lich ×1 (20–60) | wisp_lantern_familiar ×2 (14–60) | hacker_relic_crate | relic_forbidden_scrolls |
| `herbalist_valley` | 1 | goblin_scavenger ×2 (60–125), goblin_thief ×1 (55–125) | — | npc_alchemist_elder ×1 (8–24), fauna_crystal_fox ×2 (30–110) | clutter_tea_service, tower_alchemy_hearth | — |
| `floppy_badlands` | 3 | enemy_bit_crawler ×4 (30–120), enemy_hex_hound ×2 (45–122), enemy_checksum_mimic ×1 (20–70), enemy_sector_warden ×1 (40–115), goblin_tinkerer ×1 (24–80) | — | — | — | relic_floppy_cipher |
| `sector_zero_rift` | 3 | hacker_phantom ×2 (30–130), monster_glitch_wraith ×2 (36–135), enemy_cipher_shade ×1 (40–135), enemy_sector_warden ×2 (24–90), enemy_voidglass_knight ×1 (40–120), enemy_syntax_gargoyle ×1 (50–135) | boss_hacker_avatar ×1 (30–80) | — | — | relic_floppy_cipher |

- At most 4 ordinary hostiles in a tier 1 biome, 10 in tier 2 and 12 in tier 3. These are residents, not wave sizes.
- Each boss appears in one biome only, and never in tier 1.
- **No hostile spawns within 12 m of a lit amber lamp**, except in camps that belong to the enemy. The spawner has to apply this; the tables do not.
- Fauna sits near water and lamps, so a place looks alive before it looks dangerous.

## 8. Every model and where it is used

All 198 dressing, creature and structure GLBs from `models_v2`, `models_v3` and `models_v4_pack` have a role, and all are on disk. "Pocket" means roadside pockets and "scatter" means the biome's MultiMeshes.

Left out on purpose: `backpacks_gear`, `outfits_cosmetics`, `weapons_foci`, `wizard_v2` and `backpack_v2`, which the wizard wears, holds or is; and `spell_vfx`, which spells spawn, apart from the rune ring and the rift.

| Folder | Asset | Used in |
|---|---|---|
| `models_v2` | camp_lantern_v2 | all 16 biomes (POI and pockets) |
| `models_v2` | castle_balcony_overhang_v2 | citadel (interior) |
| `models_v2` | castle_banner_v2 | citadel (POI) |
| `models_v2` | castle_bookshelf_v2 | citadel (interior) |
| `models_v2` | castle_chandelier_v2 | citadel (interior) |
| `models_v2` | castle_cliff_turret_v2 | citadel (interior) |
| `models_v2` | castle_mountain_envelope_v2 | citadel (interior) |
| `models_v2` | castle_reliquary_chest_v2 | citadel (interior) |
| `models_v2` | castle_rock_interior_v2 | citadel (interior) |
| `models_v2` | castle_scrying_orb_v2 | citadel (interior) |
| `models_v2` | crystal_formation_v2 | waystone_cove (scatter), crystal_mines (POI+scatter) |
| `models_v2` | forage_berry_bush_v2 | sanctuary (scatter), root_hollow (scatter), briar_deep (scatter), windmill_terrace (scatter), lantern_harbor (scatter), herbalist_valley (scatter) |
| `models_v2` | forage_herb_flower_v2 | sanctuary (scatter), citadel (scatter), waystone_cove (scatter), emerald_fen (scatter), oracle_highlands (scatter), sunken_ruins (scatter), windmill_terrace (scatter), lantern_harbor (scatter), observatory_ridge (scatter), herbalist_valley (scatter), floppy_badlands (scatter) |
| `models_v2` | forage_mushroom_v2 | root_hollow (scatter), waystone_cove (scatter), emerald_fen (scatter), briar_deep (scatter), sunken_ruins (scatter), crystal_mines (scatter), sunken_crypts (scatter), herbalist_valley (scatter), sector_zero_rift (scatter) |
| `models_v2` | goblin_aggressive_v2 | briar_deep (hostile) |
| `models_v2` | goblin_burrow_v2 | root_hollow (POI), briar_deep (POI) |
| `models_v2` | goblin_scavenger_v2 | root_hollow (hostile), waystone_cove (hostile), windmill_terrace (hostile), herbalist_valley (hostile) |
| `models_v2` | goblin_thief_v2 | root_hollow (hostile), windmill_terrace (hostile), lantern_harbor (hostile), herbalist_valley (hostile) |
| `models_v2` | oracle_scholar_v2 | citadel (neutral) |
| `models_v2` | oracle_warden_v2 | citadel (neutral), oracle_highlands (neutral) |
| `models_v2` | outpost_shack_v2 | emerald_fen (POI), crystal_mines (POI), herbalist_valley (POI) |
| `models_v2` | ruin_arch_v2 | waystone_cove (POI), oracle_highlands (POI), sunken_ruins (POI) |
| `models_v2` | sanctuary_alchemy_cauldron | sanctuary (POI), herbalist_valley (POI) |
| `models_v2` | sanctuary_spell_lectern | sanctuary (POI) |
| `models_v2` | sanctuary_tailor_stall | sanctuary (POI) |
| `models_v2` | tree_hero_v2 | sanctuary (POI+scatter), root_hollow (POI+scatter), briar_deep (POI+scatter), herbalist_valley (POI+scatter) |
| `models_v2` | waystone_gateway_v2 | all six waystones |
| `models_v3` | citadel_v3_cavern_vestibule | citadel (interior) |
| `models_v3` | citadel_v3_exterior_facade | citadel (backdrop), beacon: Citadel Facade |
| `models_v3` | citadel_v3_interior_shell | citadel (interior) |
| `models_v3` | citadel_v3_mountain_massif | citadel (backdrop) |
| `models_v3` | sanctuary_compass_hearth_v3 | sanctuary (POI) |
| `models_v4_pack/buildings` | bldg_goblin_scrap_hut_v4 | briar_deep (POI) |
| `models_v4_pack/buildings` | bldg_herbalist_cottage_v4 | windmill_terrace (POI), lantern_harbor (POI), herbalist_valley (POI) |
| `models_v4_pack/buildings` | bldg_shrine_gazebo_v4 | sanctuary (POI), observatory_ridge (POI), beacon: Observatory Dome |
| `models_v4_pack/buildings` | bldg_watchtower_ruin_v4 | oracle_highlands (POI), briar_deep (POI), beacon: Crown Watch |
| `models_v4_pack/buildings` | bldg_wayfarer_tent_v4 | sanctuary (POI), lantern_harbor (POI), observatory_ridge (POI), floppy_badlands (POI), sector_zero_rift (POI) |
| `models_v4_pack/cavern` | cavern_crystal_arch_v4 | crystal_mines (POI) |
| `models_v4_pack/cavern` | cavern_mine_cart_v4 | crystal_mines (POI) |
| `models_v4_pack/cavern` | cavern_rune_bridge_v4 | cavern span |
| `models_v4_pack/cavern` | cavern_stalagmite_spire_v4 | crystal_mines (POI+scatter) |
| `models_v4_pack/cavern` | cavern_suspended_cage_v4 | crystal_mines (POI) |
| `models_v4_pack/cavern` | cavern_treasure_pile_v4 | crystal_mines (POI) |
| `models_v4_pack/citadel` | citadel_alchemy_desk_v4 | citadel (interior) |
| `models_v4_pack/citadel` | citadel_brazier_stand_v4 | citadel (POI), observatory_ridge (POI) |
| `models_v4_pack/citadel` | citadel_orrery_v4 | citadel (interior), observatory_ridge (POI) |
| `models_v4_pack/citadel` | citadel_tapestry_frame_v4 | citadel (interior) |
| `models_v4_pack/citadel` | citadel_throne_chair_v4 | citadel (interior) |
| `models_v4_pack/citadel` | citadel_weapon_rack_v4 | citadel (interior) |
| `models_v4_pack/companions_units` | comp_sporeling_sprite_v4 | root_hollow (fauna) |
| `models_v4_pack/companions_units` | comp_wizard_cat_v4 | sanctuary (fauna) |
| `models_v4_pack/companions_units` | enemy_grimoire_mimic_v4 | citadel (hostile) |
| `models_v4_pack/companions_units` | enemy_voidglass_knight_v4 | sector_zero_rift (hostile) |
| `models_v4_pack/companions_units` | fauna_lunar_moth_v4 | emerald_fen (fauna), observatory_ridge (fauna) |
| `models_v4_pack/companions_units` | npc_alchemist_elder_v4 | sanctuary (friend), herbalist_valley (friend) |
| `models_v4_pack/cove` | cove_fishing_shrine_v4 | waystone_cove (POI), lantern_harbor (POI) |
| `models_v4_pack/cove` | cove_floating_buoy_v4 | waystone_cove (POI), lantern_harbor (POI) |
| `models_v4_pack/cove` | cove_lighthouse_beacon_v4 | lantern_harbor (POI), beacon: Harbor Light |
| `models_v4_pack/cove` | cove_sunken_ship_rib_v4 | waystone_cove (POI) |
| `models_v4_pack/cove` | cove_waterwheel_mill_v4 | emerald_fen (POI), lantern_harbor (POI) |
| `models_v4_pack/cove` | cove_wizard_rowboat_v4 | waystone_cove (POI), lantern_harbor (POI) |
| `models_v4_pack/creatures_gear` | hacker_phantom_v4 | sector_zero_rift (hostile) |
| `models_v4_pack/creatures_gear` | skeleton_sentinel_v4 | oracle_highlands (hostile), sunken_ruins (hostile), observatory_ridge (hostile), sunken_crypts (hostile) |
| `models_v4_pack/creatures_gear` | wisp_lantern_familiar_v4 | sunken_ruins (fauna), sunken_crypts (fauna) |
| `models_v4_pack/creatures_gear` | wizard_hat_relic_v4 | root_hollow (prize) |
| `models_v4_pack/creatures_gear` | wizard_staff_aetherite_v4 | emerald_fen (prize) |
| `models_v4_pack/crypt_gothic` | crypt_bell_archway_v4 | sunken_ruins (POI), sunken_crypts (POI) |
| `models_v4_pack/crypt_gothic` | crypt_gothic_mausoleum_v4 | sunken_crypts (POI) |
| `models_v4_pack/crypt_gothic` | crypt_headstone_cluster_v4 | sunken_ruins (POI+scatter+pocket), sunken_crypts (POI+scatter+pocket) |
| `models_v4_pack/crypt_gothic` | crypt_iron_candelabra_v4 | sunken_ruins (POI), sunken_crypts (POI) |
| `models_v4_pack/crypt_gothic` | crypt_sarcophagus_v4 | sunken_crypts (POI) |
| `models_v4_pack/crypt_gothic` | crypt_soul_lantern_post_v4 | sunken_crypts (POI) |
| `models_v4_pack/enemies_goblins` | enemy_goblin_bomber_v4 | briar_deep (hostile) |
| `models_v4_pack/enemies_goblins` | enemy_goblin_brute_v4 | briar_deep (hostile) |
| `models_v4_pack/enemies_goblins` | enemy_goblin_king_v4 | briar_deep (boss) |
| `models_v4_pack/enemies_goblins` | enemy_goblin_rat_rider_v4 | briar_deep (hostile) |
| `models_v4_pack/enemies_goblins` | enemy_goblin_shaman_v4 | briar_deep (hostile) |
| `models_v4_pack/enemies_goblins` | enemy_goblin_trapper_v4 | briar_deep (hostile) |
| `models_v4_pack/enemies_hacker` | enemy_bit_crawler_v4 | sunken_ruins (hostile), floppy_badlands (hostile) |
| `models_v4_pack/enemies_hacker` | enemy_checksum_mimic_v4 | crystal_mines (hostile), floppy_badlands (hostile) |
| `models_v4_pack/enemies_hacker` | enemy_cipher_shade_v4 | sunken_crypts (hostile), sector_zero_rift (hostile) |
| `models_v4_pack/enemies_hacker` | enemy_hex_hound_v4 | crystal_mines (hostile), floppy_badlands (hostile) |
| `models_v4_pack/enemies_hacker` | enemy_sector_warden_v4 | floppy_badlands (hostile), sector_zero_rift (hostile) |
| `models_v4_pack/enemies_hacker` | enemy_syntax_gargoyle_v4 | oracle_highlands (hostile), observatory_ridge (hostile), sector_zero_rift (hostile) |
| `models_v4_pack/enemies_oracle_wilds` | enemy_briar_treant_v4 | briar_deep (hostile) |
| `models_v4_pack/enemies_oracle_wilds` | enemy_crystal_basilisk_v4 | crystal_mines (hostile) |
| `models_v4_pack/enemies_oracle_wilds` | enemy_fen_stalker_v4 | waystone_cove (hostile), emerald_fen (hostile), lantern_harbor (hostile) |
| `models_v4_pack/enemies_oracle_wilds` | enemy_library_sentinel_v4 | citadel (hostile) |
| `models_v4_pack/enemies_oracle_wilds` | enemy_moonfall_lich_v4 | sunken_crypts (boss) |
| `models_v4_pack/enemies_oracle_wilds` | enemy_oracle_inquisitor_v4 | citadel (hostile), observatory_ridge (hostile) |
| `models_v4_pack/garden_alchemy` | garden_alembic_still_v4 | herbalist_valley (POI) |
| `models_v4_pack/garden_alchemy` | garden_bee_skep_hive_v4 | emerald_fen (POI), windmill_terrace (POI), herbalist_valley (POI) |
| `models_v4_pack/garden_alchemy` | garden_glass_terrarium_v4 | herbalist_valley (POI) |
| `models_v4_pack/garden_alchemy` | garden_herb_drying_rack_v4 | emerald_fen (POI), herbalist_valley (POI) |
| `models_v4_pack/garden_alchemy` | garden_raised_herb_bed_v4 | sanctuary (POI), emerald_fen (POI), herbalist_valley (POI) |
| `models_v4_pack/garden_alchemy` | garden_wheelbarrow_kit_v4 | emerald_fen (POI), windmill_terrace (POI), herbalist_valley (POI) |
| `models_v4_pack/goblin_camp` | goblin_burrow_door_v4 | root_hollow (POI), briar_deep (POI) |
| `models_v4_pack/goblin_camp` | goblin_loot_cart_v4 | root_hollow (pocket), briar_deep (POI+pocket) |
| `models_v4_pack/goblin_camp` | goblin_scrap_barricade_v4 | briar_deep (POI) |
| `models_v4_pack/goblin_camp` | goblin_snare_trap_v4 | briar_deep (POI) |
| `models_v4_pack/goblin_camp` | goblin_stew_cauldron_v4 | briar_deep (POI) |
| `models_v4_pack/goblin_camp` | goblin_totem_pole_v4 | root_hollow (POI+pocket), briar_deep (POI+pocket) |
| `models_v4_pack/hacker_lore` | hacker_data_shrine_v4 | floppy_badlands (POI), sector_zero_rift (POI) |
| `models_v4_pack/hacker_lore` | hacker_floppy_monolith_v4 | floppy_badlands (POI), sector_zero_rift (POI) |
| `models_v4_pack/hacker_lore` | hacker_glitch_crystal_v4 | sunken_ruins (POI), crystal_mines (pocket), floppy_badlands (POI+scatter+pocket), sector_zero_rift (POI+scatter+pocket) |
| `models_v4_pack/hacker_lore` | hacker_relic_crate_v4 | crystal_mines (pocket), sunken_crypts (interior), floppy_badlands (POI+pocket), sector_zero_rift (POI+pocket) |
| `models_v4_pack/hacker_lore` | hacker_terminal_lectern_v4 | floppy_badlands (POI), sector_zero_rift (POI) |
| `models_v4_pack/hacker_lore` | hacker_ward_pylon_v4 | floppy_badlands (POI), sector_zero_rift (POI) |
| `models_v4_pack/horizon_landmarks` | landmark_crystal_geyser_v4 | crystal_mines (POI) |
| `models_v4_pack/horizon_landmarks` | landmark_floating_obelisk_v4 | floppy_badlands (POI), beacon: Sector-Zero Monolith |
| `models_v4_pack/horizon_landmarks` | landmark_lunar_arch_v4 | beacon: Lunar Arch |
| `models_v4_pack/horizon_landmarks` | landmark_waystone_tier2_v4 | finished waystone |
| `models_v4_pack/horizon_landmarks` | landmark_windmill_tower_v4 | windmill_terrace (POI), beacon: Windmill Ridge |
| `models_v4_pack/legendary_bosses` | boss_amethyst_wyrm_v4 | crystal_mines (boss) |
| `models_v4_pack/legendary_bosses` | boss_astral_archon_v4 | citadel (boss) |
| `models_v4_pack/legendary_bosses` | boss_fen_bog_titan_v4 | sunken_ruins (boss) |
| `models_v4_pack/legendary_bosses` | boss_goblin_scrap_walker_v4 | briar_deep (boss) |
| `models_v4_pack/legendary_bosses` | boss_hacker_avatar_v4 | sector_zero_rift (boss) |
| `models_v4_pack/modular_kits` | kit_gothic_fence_v4 | sanctuary (POI), citadel (POI), sunken_crypts (POI) |
| `models_v4_pack/modular_kits` | kit_ivy_lantern_trellis_v4 | sanctuary (POI+pocket), root_hollow (pocket), emerald_fen (POI+pocket), lantern_harbor (pocket), herbalist_valley (POI+pocket) |
| `models_v4_pack/modular_kits` | kit_market_clutter_cluster_v4 | sanctuary (POI), waystone_cove (POI), emerald_fen (pocket), oracle_highlands (pocket), briar_deep (pocket), windmill_terrace (POI+pocket), crystal_mines (pocket), lantern_harbor (POI), observatory_ridge (pocket), floppy_badlands (pocket), sector_zero_rift (pocket) |
| `models_v4_pack/modular_kits` | kit_mossy_stone_wall_v4 | sanctuary (POI+pocket), citadel (POI+pocket), waystone_cove (POI+pocket), sunken_ruins (POI), windmill_terrace (POI+pocket), lantern_harbor (POI+pocket), herbalist_valley (POI+pocket) |
| `models_v4_pack/modular_kits` | kit_sanctuary_arch_gate_v4 | sanctuary (POI) |
| `models_v4_pack/modular_kits` | kit_stepping_stones_boulders_v4 | sanctuary (scatter), citadel (scatter), root_hollow (scatter), waystone_cove (POI+scatter), emerald_fen (scatter), oracle_highlands (scatter), briar_deep (scatter), sunken_ruins (scatter), windmill_terrace (scatter), lantern_harbor (scatter), observatory_ridge (scatter), herbalist_valley (scatter), floppy_badlands (scatter) |
| `models_v4_pack/monsters_2` | fauna_crystal_fox_v4 | herbalist_valley (fauna) |
| `models_v4_pack/monsters_2` | fauna_moon_owl_v4 | root_hollow (fauna), windmill_terrace (fauna), lantern_harbor (fauna) |
| `models_v4_pack/monsters_2` | monster_fen_slime_king_v4 | emerald_fen (hostile) |
| `models_v4_pack/monsters_2` | monster_glitch_wraith_v4 | sunken_crypts (hostile), sector_zero_rift (hostile) |
| `models_v4_pack/monsters_2` | monster_mimic_chest_v4 | crystal_mines (hostile) |
| `models_v4_pack/monsters_2` | monster_moss_golem_v4 | sunken_ruins (hostile) |
| `models_v4_pack/monuments` | statue_gargoyle_perch_v4 | citadel (POI) |
| `models_v4_pack/monuments` | statue_lunar_sundial_v4 | citadel (POI), oracle_highlands (POI), observatory_ridge (POI) |
| `models_v4_pack/monuments` | statue_owl_fountain_v4 | sanctuary (POI) |
| `models_v4_pack/monuments` | statue_sunken_guardian_v4 | sunken_ruins (POI), sunken_crypts (POI) |
| `models_v4_pack/monuments` | statue_three_wizards_v4 | sanctuary (POI) |
| `models_v4_pack/mountain_highlands` | mtn_crystal_spire_crag_v4 | citadel (scatter), crystal_mines (POI+scatter), observatory_ridge (POI+scatter), sector_zero_rift (scatter) |
| `models_v4_pack/mountain_highlands` | mtn_moonflower_clump_v4 | citadel (scatter+pocket), waystone_cove (pocket), oracle_highlands (POI+scatter+pocket), sunken_ruins (pocket), windmill_terrace (scatter), crystal_mines (pocket), observatory_ridge (POI+scatter+pocket), sunken_crypts (pocket), herbalist_valley (scatter), floppy_badlands (scatter+pocket) |
| `models_v4_pack/mountain_highlands` | mtn_observatory_telescope_v4 | observatory_ridge (POI) |
| `models_v4_pack/mountain_highlands` | mtn_rope_bridge_span_v4 | chasm span |
| `models_v4_pack/mountain_highlands` | mtn_stone_cairn_shrine_v4 | citadel (POI+pocket), waystone_cove (POI+pocket), oracle_highlands (POI+pocket), sunken_ruins (pocket), crystal_mines (pocket), observatory_ridge (POI+pocket), sunken_crypts (pocket), floppy_badlands (POI+pocket), sector_zero_rift (POI) |
| `models_v4_pack/mountain_highlands` | mtn_twisted_cypress_v4 | citadel (POI+scatter), observatory_ridge (POI+scatter) |
| `models_v4_pack/npcs_fauna` | fauna_fen_glow_toad_v4 | waystone_cove (fauna), emerald_fen (fauna) |
| `models_v4_pack/npcs_fauna` | fauna_lantern_stag_v4 | oracle_highlands (fauna) |
| `models_v4_pack/npcs_fauna` | goblin_tinkerer_v4 | briar_deep (hostile), floppy_badlands (hostile) |
| `models_v4_pack/npcs_fauna` | npc_tailor_quartermaster_v4 | sanctuary (friend) |
| `models_v4_pack/npcs_fauna` | wizard_astromancer_v4 | sanctuary (friend) |
| `models_v4_pack/npcs_fauna` | wizard_herbalist_v4 | sanctuary (friend) |
| `models_v4_pack/relics` | relic_astral_grimoire_v4 | citadel (prize) |
| `models_v4_pack/relics` | relic_floppy_cipher_v4 | floppy_badlands (prize), sector_zero_rift (prize) |
| `models_v4_pack/relics` | relic_forbidden_scrolls_v4 | sunken_crypts (prize) |
| `models_v4_pack/relics` | relic_fractured_crown_v4 | briar_deep (prize) |
| `models_v4_pack/relics` | relic_potion_trio_v4 | sanctuary (prize) |
| `models_v4_pack/relics` | relic_sector_zero_astrolabe_v4 | observatory_ridge (prize) |
| `models_v4_pack/relics` | relic_voidglass_focus_stand_v4 | crystal_mines (prize) |
| `models_v4_pack/sanctuary` | sanctuary_notice_board_v4 | sanctuary (POI), citadel (POI), lantern_harbor (POI) |
| `models_v4_pack/sanctuary` | sanctuary_potion_rack_v4 | sanctuary (POI), herbalist_valley (POI) |
| `models_v4_pack/sanctuary` | sanctuary_signpost_v4 | sanctuary (POI+pocket), citadel (pocket), root_hollow (POI), waystone_cove (pocket), emerald_fen (POI), windmill_terrace (POI+pocket), lantern_harbor (POI+pocket), herbalist_valley (pocket) |
| `models_v4_pack/sanctuary` | sanctuary_supply_wagon_v4 | sanctuary (POI), citadel (POI), windmill_terrace (POI), lantern_harbor (POI) |
| `models_v4_pack/sanctuary` | sanctuary_well_v4 | sanctuary (POI), windmill_terrace (POI), herbalist_valley (POI) |
| `models_v4_pack/sanctuary` | sanctuary_wood_bench_v4 | sanctuary (POI+pocket), citadel (POI+pocket), root_hollow (pocket), waystone_cove (POI+pocket), emerald_fen (POI+pocket), oracle_highlands (POI+pocket), briar_deep (pocket), sunken_ruins (POI+pocket), windmill_terrace (POI+pocket), crystal_mines (pocket), lantern_harbor (POI+pocket), observatory_ridge (POI+pocket), herbalist_valley (POI+pocket), floppy_badlands (pocket), sector_zero_rift (POI+pocket) |
| `models_v4_pack/scholar_clutter` | clutter_arcane_hourglass_v4 | observatory_ridge (interior) |
| `models_v4_pack/scholar_clutter` | clutter_bard_instruments_v4 | sanctuary (interior) |
| `models_v4_pack/scholar_clutter` | clutter_book_stacks_v4 | citadel (interior) |
| `models_v4_pack/scholar_clutter` | clutter_crystal_scales_v4 | root_hollow (interior) |
| `models_v4_pack/scholar_clutter` | clutter_map_table_v4 | citadel (interior) |
| `models_v4_pack/scholar_clutter` | clutter_tea_service_v4 | sanctuary (interior), herbalist_valley (interior) |
| `models_v4_pack/spell_vfx` | vfx_hacker_ascii_rift_v4 | sector_zero_rift (POI) |
| `models_v4_pack/spell_vfx` | vfx_waystone_rune_ring_v4 | all six waystones |
| `models_v4_pack/tavern_inn` | tavern_bunk_cot_v4 | sanctuary (interior) |
| `models_v4_pack/tavern_inn` | tavern_keg_bar_v4 | sanctuary (interior) |
| `models_v4_pack/tavern_inn` | tavern_moon_clock_v4 | windmill_terrace (interior) |
| `models_v4_pack/tavern_inn` | tavern_round_table_v4 | sanctuary (interior) |
| `models_v4_pack/tavern_inn` | tavern_rug_cushion_set_v4 | sanctuary (interior) |
| `models_v4_pack/tavern_inn` | tavern_stone_hearth_v4 | sanctuary (interior) |
| `models_v4_pack/trees_flora` | flora_fen_reeds_lilies_v4 | waystone_cove (POI+scatter), emerald_fen (POI+scatter), sunken_ruins (scatter), lantern_harbor (scatter), sunken_crypts (scatter) |
| `models_v4_pack/trees_flora` | flora_glow_fungi_cluster_v4 | sanctuary (scatter+pocket), root_hollow (POI+scatter+pocket), waystone_cove (scatter), emerald_fen (scatter+pocket), briar_deep (scatter), sunken_ruins (POI+scatter), crystal_mines (scatter), lantern_harbor (scatter+pocket), sunken_crypts (scatter), herbalist_valley (scatter+pocket), sector_zero_rift (scatter) |
| `models_v4_pack/trees_flora` | flora_woodland_fern_shrub_v4 | all 16 biomes, root_hollow (POI) |
| `models_v4_pack/trees_flora` | tree_aether_crystal_v4 | crystal_mines (POI+scatter), floppy_badlands (POI+scatter), sector_zero_rift (POI+scatter) |
| `models_v4_pack/trees_flora` | tree_marsh_willow_v4 | waystone_cove (POI+scatter), emerald_fen (POI+scatter), sunken_ruins (POI+scatter), lantern_harbor (POI+scatter), sunken_crypts (POI+scatter) |
| `models_v4_pack/trees_flora` | tree_moor_pine_v4 | citadel (POI+scatter), oracle_highlands (POI+scatter), windmill_terrace (POI+scatter), crystal_mines (scatter), observatory_ridge (POI+scatter), floppy_badlands (scatter), sector_zero_rift (scatter) |
| `models_v4_pack/trees_flora` | tree_twilight_oak_v4 | sanctuary (POI+scatter), root_hollow (POI+scatter), waystone_cove (scatter), emerald_fen (scatter), briar_deep (POI+scatter), sunken_ruins (POI+scatter), windmill_terrace (POI+scatter), lantern_harbor (scatter), sunken_crypts (scatter), herbalist_valley (POI+scatter) |
| `models_v4_pack/vehicles_mounts` | veh_aether_skiff_v4 | lantern_harbor (POI) |
| `models_v4_pack/vehicles_mounts` | veh_broomstick_rack_v4 | sanctuary (POI) |
| `models_v4_pack/vehicles_mounts` | veh_crystal_sled_v4 | crystal_mines (POI), floppy_badlands (POI) |
| `models_v4_pack/vehicles_mounts` | veh_pack_mule_v4 | windmill_terrace (POI) |
| `models_v4_pack/vehicles_mounts` | veh_wizard_caravan_v4 | windmill_terrace (POI) |
| `models_v4_pack/wilderness` | briar_gnarled_stump_v4 | root_hollow (POI+scatter), emerald_fen (scatter), briar_deep (POI+scatter), sunken_crypts (scatter) |
| `models_v4_pack/wilderness` | fen_wooden_dock_v4 | waystone_cove (POI), emerald_fen (POI), lantern_harbor (POI) |
| `models_v4_pack/wilderness` | moor_stone_bridge_v4 | brook span |
| `models_v4_pack/wilderness` | ruin_broken_pillar_v4 | oracle_highlands (POI), sunken_ruins (POI+scatter+pocket), sunken_crypts (scatter+pocket), floppy_badlands (POI+scatter), sector_zero_rift (POI) |
| `models_v4_pack/wilderness` | ruin_stone_obelisk_v4 | citadel (POI), oracle_highlands (POI+scatter), sector_zero_rift (scatter) |
| `models_v4_pack/wilderness` | wild_campfire_ring_v4 | root_hollow (POI), emerald_fen (pocket), oracle_highlands (pocket), briar_deep (pocket), windmill_terrace (pocket), crystal_mines (POI+pocket), observatory_ridge (POI+pocket), floppy_badlands (POI+pocket), sector_zero_rift (POI+pocket) |
| `models_v4_pack/wizard_tower` | tower_alchemy_hearth_v4 | emerald_fen (interior), herbalist_valley (interior) |
| `models_v4_pack/wizard_tower` | tower_enchanting_anvil_v4 | crystal_mines (interior) |
| `models_v4_pack/wizard_tower` | tower_familiar_corner_v4 | observatory_ridge (interior) |
| `models_v4_pack/wizard_tower` | tower_outfit_wardrobe_v4 | sanctuary (interior) |
| `models_v4_pack/wizard_tower` | tower_spiral_stair_mod_v4 | citadel (interior) |
| `models_v4_pack/wizard_tower` | tower_stained_glass_arch_v4 | citadel (interior) |

## 9. Building it

1. Choose one layout (item 1 at the top).
2. Add LODs, joined surfaces and shared textures to the GLB loader.
3. Dress Sanctuary, Root-Hollow and Briarwood Deep only. Capture all three on the RTX 3070 Ti, and walk them.
4. Fix the ranges and densities from that capture. Then dress the rest.
5. Model the six beacons and rig the enemies alongside.

For each chunk, the streamer calls:

| Call | Gives |
|---|---|
| `scatter_chunk(biome, chunk)` | Layer → asset → array of (x, z, yaw, size) |
| `pocket_anchors(chunk_area(chunk))` | Pockets in the chunk. Skip any that fail `pocket_is_free()`, slide any on bad ground |
| `pocket_props(anchor, biome)` | The pocket's props |
| `lay_out(place.props, place.center)` | A POI's props |
| `lamps(props)` | Lamps for the light pool |
| `starts_lit(biome)` | Whether roadside lamps burn from the start |

The recipes give x and z only. The terrain supplies height, and drops scatter that lands on a road, in water or on a cliff.

### Checks

From the repository root:

```bash
godot --headless --path game --script res://cozy_lab/world_v8/verify_world_v8_recipes.gd
```

It exits 0 when all is well and 1 otherwise. It checks that every referenced GLB exists; hubs, radii, prop gaps and POI spacing; that POI roads are clear; the 35 m rule; all 625 chunks against the budget; spawn caps; and that every prototype biome resolves. Last run, 30 December 2026: **5,859 checks, 0 failed, 198 of 198 GLBs on disk.**

It does not check terrain, frame rate or looks.
