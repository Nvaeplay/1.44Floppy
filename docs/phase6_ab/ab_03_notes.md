# Oracle’s Bastion  /  Castle furnishings

[Open the A/B sheet](ab_03_castle_interiors.png) · 2752 × 1648 px · Blender 4.5.18 LTS Cycles

**Recommendation.** Use the golden orb as the floor-three landmark, place the ladder case near the library entrance, and reserve the reliquary for protected vault loot. Keep the procedural kit for narrow bays, double-sided stacks and low ceilings. The five studies are independent assets for the Cozy Lab. They total 4,064,328 bytes and exceed the standalone floppy budget.

The top strip shows crops of the existing Phase 5 hall, library and sanctum captures. The lower panels show the new models framed individually under amber and cyan studio lighting. The inset shows the same lid swung open 68°. These views compare the designs at different scales and exposures. The original four reference attachments were unavailable to inspect directly. The studies follow the written Gothic brief and existing castle imagery.

## Geometry and placement

Godot coordinates in metres, ordered X, Y, Z. Y points up and the front faces +Z. All root transforms are identity. Each asset has one material with four embedded 512 × 512 maps covering base color, tangent-space normal, packed roughness and metallic, and emission. No lights or cameras are needed from the GLBs.

| Version B model | Tris | Bytes | Minimum XYZ | Maximum XYZ | Origin |
|---|---:|---:|---|---|---|
| [Chandelier](../../game/cozy_lab/assets/models_v2/castle_chandelier_v2.glb) | 3,710 | 779,356 | −1.30, −1.60, −1.30 | 1.30, 0, 1.30 | Ceiling hook |
| [Bookshelf](../../game/cozy_lab/assets/models_v2/castle_bookshelf_v2.glb) | 3,998 | 979,536 | −1.20, 0, −0.31 | 1.20, 3.75, 0.31 | Base center, ladder included |
| [Scrying orb](../../game/cozy_lab/assets/models_v2/castle_scrying_orb_v2.glb) | 5,416 | 1,104,224 | −1.50, 0, −1.50 | 1.50, 3.60, 1.50 | Dais center at floor |
| [Banner](../../game/cozy_lab/assets/models_v2/castle_banner_v2.glb) | 1,481 | 553,520 | −0.55, −2.737, −0.054560 | 0.55, 0.063, 0.236594 | Crossbar axis |
| [Reliquary](../../game/cozy_lab/assets/models_v2/castle_reliquary_chest_v2.glb) | 2,536 | 647,692 | −0.575, 0, −0.36 | 0.575, 0.85, 0.36 | Base center, lid closed |

- **Orb.** The 728-triangle `OrbCore` and three 576-triangle meshes `AstrolabeRing1`, `AstrolabeRing2`, `AstrolabeRing3` all pivot at (0, 2.42, 0). The ring tilts are baked into the geometry. Rotate the nodes individually, preserving their translations. The smallest conservative radial gap is 0.017 m between rings two and three. The fixed `EclipticDais` contributes 2,960 triangles.
- **Chest.** `ChestLid` has 1,118 triangles with its origin at (0, 0.50, −0.34). Rotate about local X with a negative angle to raise the front. The 1,418-triangle `ReliquaryHull` includes the crystals. Version A splits a partly open model around its own hinge at runtime. B starts closed and already has its hinge, so bind that node directly.
- **Banner.** Allow 0.063 m above the crossbar for the spear tips and at least 0.055 m behind the rod for folds. The fringe ends 2.737 m below the rod.

## What changes by floor

| Space | Version A | Version B and placement advice |
|---|---|---|
| I · Great Hall | Two iron hoops, straight stays and simple candles. Flat forked cloth carries a diamond. | Four linked chains support a twelve-candle crown with cusped scrollwork. Pleats and a raised astrolabe repeat the sanctum motif. Hang the crown from the ceiling anchor and check the 1.60 m drop along player routes. |
| II · Grand Library | Resizable shelf runs use instanced books and separate ladders. | A pointed arch and pilasters frame six shelves of gold-banded spines, scrolls and brass stops. The fixed upper rail and ten-rung ladder make a focal bay. Avoid duplicating a free-standing ladder in front. |
| III · Oracle Sanctum | Eight candles surround a stepped dais. The procedural orb sits at 1.85 m with three simple hoops. | A larger, marbled gold core rises above a bronze cradle and four cyan crystal pedestals. Recenter any light shaft on the new core and preserve the room’s existing light budget. |
| III · Vault | The generic loot model shares its split-lid treatment with ordinary chests. | Gilded straps, amethyst settings and a glowing interior distinguish protected treasure. Check the wider 1.15 m hull and the open lid against nearby walls. |

## Verification and reproduction

Godot 4.7.2 headless loaded all five GLBs from memory. **17,141 triangles, zero lights, zero errors, zero failed checks.** The checker measures transformed vertices with a 0.00002 m tolerance and checks material maps, topology, names, pivots and triangle budgets. It bounds every orb triangle radially to verify separation at arbitrary ring rotations. The plate was visually inspected. Gameplay placement, interaction, exposure and frame rate remain untested. No gameplay changes were made.

From the project root, the [builder](../../game/cozy_lab/tools/blender_v2/build_castle_furnishings_v2.py) pipes six rendered views to the [sheet compositor](../../game/cozy_lab/tools/blender_v2/stitch_ab_03.py). The compositor uses Windows fonts, Python, Pillow, NumPy and the existing Phase 5 capture files. Set `A3_RENDER=0` for model export only.

```powershell
$env:A3_PYTHON = (Get-Command python.exe | Select-Object -First 1).Source
powershell -ExecutionPolicy Bypass -File game/diorama/tools/run_blender.ps1 game/cozy_lab/tools/blender_v2/build_castle_furnishings_v2.py -TimeoutSeconds 780
godot --headless --path game --script res://cozy_lab/tools/blender_v2/check_ab_03.gd
```

[Godot asset checker](../../game/cozy_lab/tools/blender_v2/check_ab_03.gd)
