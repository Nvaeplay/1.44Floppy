# World landmarks · A/B study 05

[Open the ten-panel Cycles sheet](ab_05_world_landmarks.png)

**Recommendation** — Use the B lantern and outpost together for inhabited areas. Reserve the tree for prominent clearings. Use the new arch specifically for paths, and keep the broken wall where the level needs a barrier. The B waystone suits a portal that players can see through. Keep A available when a distant, conspicuous extraction beacon is more important.

## Measurements

Godot 4.7.2 stable loaded the five raw GLBs through GLTFDocument without editor import. The final run reported **0 errors and 0 lights**. All nodes have identity transforms. The bottom of each model is Y = 0, with the horizontal bounding box centered on the origin. Coordinates below are Godot XYZ in metres, rounded to the millimetre.

| Model | A tris | B tris | B minimum | B maximum | B width × height × depth |
|---|---:|---:|---|---|---|
| Twilight tree | 6,351 | 5,878 | (−3.400, 0, −3.110) | (3.400, 7.500, 3.110) | 6.800 × 7.500 × 6.220 |
| Waystone | 8,423 | 6,388 | (−2.200, 0, −0.758) | (2.200, 4.800, 0.758) | 4.400 × 4.800 × 1.516 |
| Camp lantern | 600 | 1,002 | (−0.564, 0, −0.290) | (0.564, 2.800, 0.290) | 1.128 × 2.800 × 0.580 |
| Outpost | 2,244 | 4,092 | (−1.900, 0, −1.700) | (1.900, 4.600, 1.700) | 3.800 × 4.600 × 3.400 |
| Ruin wall → arch | 1,128 | 2,768 | (−2.100, 0, −0.590) | (2.100, 3.800, 0.590) | 4.200 × 3.800 × 1.180 |

Each B asset embeds a 512 × 512 base-color atlas and a 512 × 512 packed roughness/metallic atlas. Emissive surfaces reuse the color atlas. The verifier checks texture sizes, required mesh names, emission, bounds, transforms, triangle budgets and light counts.

## Visual review

- **Tree** — A has a more legible fork and individually defined foliage. B raises the silhouette, deepens the fluted roots and groups foliage into violet tiers with folded leaf tips. The denser crown hides more of the branches. Allow for a measured 3.445 m maximum canopy radius. TreeTrunk and TreeCanopy remain separate.
- **Waystone** — A fills the opening with a bright vortex. B uses a thin mint ring, chiseled stones and inset punctuation to leave the view ahead clear. The ring may need extra contrast against bright scenery. PortalGlow contains only the halo, with the Halo material name used by the existing spin logic. Fixed inscriptions use Circuit on WaystoneBody. There is no opaque portal veil. The stonework leaves 2.680 m clear through 2.40 m of headroom, excluding the visual effect.
- **Lantern** — A has a sturdy wooden crossbar. B uses a curved iron hook and a larger amber core visible through faceted glass. LanternGlow contains separate glass and candle surfaces. Check glass sorting and the visibility of the fine hook at gameplay distance before adoption.
- **Outpost** — A has a broader roof and a sheltered entrance. B gives the smaller footprint a curved slate roof, layered chimney, herb boxes and warmer timber. WindowGlow includes the attic diamond and mullioned panes. The brighter windows make the building easier to spot.
- **Ruin** — A reads as a broken barrier. B frames a route with a pointed arch and ivy concentrated on the left pier. Its conservative central clearance is 1.732 m below 2.40 m, including projecting leaves. A wall-shaped collision volume would block this opening.

## Proof and scope

Blender 4.5.18 LTS reimported each GLB into Cycles at 16 samples. Both rows use identical camera settings, lighting, ground and exposure within each column. The orthographic frame changes between columns. A retains its original buried foundations. Materials are the embedded GLB materials, before any game shader substitutions.

The five B files total 20,128 triangles and 1,969,752 bytes on disk. That exceeds the 1,747,560-byte floppy budget even before adding a runtime. These are lab assets. No packaging, collision, gameplay animation, live lighting or deployment test was performed. Version A and gameplay code remain unchanged.

## Reproduction from the project root

Run the builder with the bundled headless wrapper and system Python with Pillow available via py. The default run builds the five models and feeds the rendered frames to stitch_ab_05.py. A5_MODE=build or A5_MODE=proof limits it to one stage.

~~~powershell
powershell -ExecutionPolicy Bypass -File game/diorama/tools/run_blender.ps1 game/cozy_lab/tools/blender_v2/build_world_landmarks_v2.py -TimeoutSeconds 900
godot.cmd --headless --path game --script res://cozy_lab/tools/blender_v2/check_ab_05.gd
~~~
