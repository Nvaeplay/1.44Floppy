# 04 · Forage, relics & field gear

[Open the Cycles comparison](ab_04_env_forage_burrow.png)

**Recommendation** — Use B for close views in the cozy lab. The bent caps, folded leaves and loaded pack read well at shoulder height. Retain A as a distance option, especially for repeated bushes. Test crystal tier recognition and the pack’s placement on the moving wizard before switching over.

## What the sheet compares

The A panels use triangles from the existing Godot builders for Twilight Cap, Starbloom Lily, Duskberry Cluster, Miststone and the tier 2 Explorer pack. Their palette colors and approximate glow are recreated in Blender. The current nest is a gameplay location with no dedicated den mesh. Its A panel records that absence.

B panels use the exported GLBs reloaded into Blender 4.5.18 LTS. Both columns use the same Cycles lighting and orthographic camera. Each subject is independently framed for detail. The sheet does not show relative world scale, Godot shaders, animations or postprocessing. All studio lights belong to the proof scene only.

## Godot 4.7.2 headless measurements

Six scenes loaded with **0 errors, 0 lights**. All meshes have identity transforms. Each file contains a pair of 512 × 512 PNG atlases for base color and packed roughness/metallic data. The emissive material reuses the pigment map. The verifier checks the embedded buffers, texture dimensions, names, glow, bounds and triangle budgets. XYZ values below are in metres, rounded to six decimals from mesh vertices. The size check uses a 0.00001 m tolerance.

| GLB | Triangles | Bytes | Minimum XYZ | Maximum XYZ | Width × height × depth |
|---|---:|---:|---|---|---|
| forage_mushroom_v2 | 1,265 | 137,988 | −0.375, 0, −0.321228 | 0.375, 0.65, 0.321228 | 0.75 × 0.65 × 0.642455 |
| forage_herb_flower_v2 | 1,208 | 138,372 | −0.35, 0, −0.334927 | 0.35, 0.6, 0.334927 | 0.7 × 0.6 × 0.669855 |
| forage_berry_bush_v2 | 1,460 | 148,592 | −0.5, 0, −0.531064 | 0.5, 0.85, 0.531064 | 1 × 0.85 × 1.062128 |
| crystal_formation_v2 | 994 | 170,036 | −0.65, 0, −0.627522 | 0.65, 1.8, 0.627522 | 1.3 × 1.8 × 1.255043 |
| goblin_burrow_v2 | 2,696 | 298,664 | −1.1, 0, −0.9 | 1.1, 1.35, 0.9 | 2.2 × 1.35 × 1.8 |
| backpack_v2 | 1,688 | 244,900 | −0.22, −0.26, −0.28 | 0.22, 0.26, 0 | 0.44 × 0.52 × 0.28 |
| **Total** | **9,311** | **1,138,552** | | | |

The models alone consume about 65% of the 1,747,560-byte jam limit. This is a lab art set. Shipping size and runtime performance have not been measured.

## Art and integration notes

- **Twilight cap.** A uses a bright band and raised spots on four simple caps. B has three curved stems, spotted velvet caps and a ribbed underside. Leave `Mycelium` on the ground after picking. Hide `VelvetCaps` and `CapGlow` together. For Moonveil, recolor the cap finish as well as the rim.
- **Starbloom.** A has a single bloom and closed bud. B has a large star and two smaller flowers over a silver-jade rosette. Keep `Rosette` and remove `Stalks` with `PetalGlow` on harvest. The shared silhouette makes Silverleaf and Aether Fern color variants. Keep A’s distinct fronds if fern recognition matters.
- **Duskberry.** A places small fruit on chunky dark masses. B hangs six bunches against folded plum and emerald leaves. Hide `BerryGlow` independently of `Bramble`.
- **Miststone.** B frames seven spires with a mossy segmented socket. Keep `StoneBase` fixed while changing `CrystalShards`. The fine fractures are static. For Miststone, Verdant Shard, Aetherite, Voidglass and Astral Heart, derive tint from luminance and apply the tier hue to both base and emission. Multiplying the blue texture alone will mute amber. A’s distinct tier shapes, progressive cracking and broken stumps still require gameplay treatment.
- **Burrow.** Face the +Z entrance toward the approach. The arch and dangling charms frame a dark recess. The crate and reward glint are separate `LootCrate` and `StashGlow` meshes, independent of `Hollow` and `Lintel`. This is a visual prop with no traversal or collision setup.
- **Explorer pack.** A includes shoulder loops and three belts. B uses two buckled straps, stitched seams, a star-patterned roll, wax-sealed tube and faceted `VialGlow`. The plane at Z = 0 contacts the cloak, centered on X and Y. The bag projects toward −Z. A’s mount references the bag center. Align B’s contact plane to the cloak on `Pelvis_Cloak` before testing sway. Scale `Bag` from that plane and check clearance with `Kit` at full inventory.

All five ground props rest at Y = 0. No changes were made to gameplay or Version A. Runtime tinting, picking, cracking, den placement and rig fit remain untested.

## Reproduce from the project root

The Blender pass exports the GLBs and writes the unlabelled proof. Run the Pillow step once afterward. The verification script reads GLBs directly and does not require editor import.

```powershell
powershell -ExecutionPolicy Bypass -File K:\Data\Code\Claude\1.44Floppy\game\diorama\tools\run_blender.ps1 game/cozy_lab/tools/blender_v2/build_env_props_v2.py -TimeoutSeconds 900
python game/cozy_lab/tools/blender_v2/stitch_ab_04.py
godot --headless --path game --script res://cozy_lab/tools/blender_v2/check_ab_04.gd
```
