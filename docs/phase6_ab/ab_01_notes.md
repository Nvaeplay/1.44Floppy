# A1 · Wizard and goblins

[Open the Cycles comparison](ab_01_wizard_and_goblins.png)

**Recommendation** — Use B for the Cozy Lab comparison. The scavenger’s leaf crown, thief’s hooked cowl and raider’s broad shoulders and cleaver distinguish their roles even without relying on eye color. B’s wizard retains the bent hat and bell silhouette. The bigger payoff is from behind, where the stitched crescent, stars and raised hem remain legible. A’s high-contrast pixel edging is stronger at very small sizes and its wizard costs 3,828 fewer triangles.

## Export measurements

| Model | A triangles | B triangles | B budget | B bytes | Embedded 512 × 512 images |
|---|---:|---:|---:|---:|---:|
| Wizard | 3,475 | 7,303 | 4,000–7,500 | 2,373,132 | 7 |
| Scavenger | 7,676 | 7,532 | 5,000–8,000 | 2,370,900 | 4 |
| Thief | 7,676 | 7,130 | 5,000–8,000 | 2,302,056 | 4 |
| Aggressive raider | 7,676 | 7,784 | 5,500–8,500 | 2,402,728 | 4 |

All three goblins share the same A reference. Counts include hidden relic geometry. B totals **9,448,816 bytes** of development assets. Each GLB alone exceeds the 1,747,560-byte floppy limit. Keep these in the lab and out of the standalone jam build.

## Art direction

- **Wizard** — Deeper pleats and a raised gold border frame the purple cloth. The embroidery follows the cloak UVs as the hem moves. A twin-strand hat braid and brass buckle sit above the brim. A star pins the layered scarf. Carved spirals, leather windings and a gold cage surround the staff’s faceted cyan crystal.
- **Scavenger** — Broad folded ears and round amber eyes give the forager a curious expression. Bark ridges, mossy overlapping leaves, a twine-bound satchel and a warm hanging lantern frame the long root fingers.
- **Thief** — A narrow, lower profile, violet hood, folded mask and cyan eyes distinguish the thief. Silver picks stand above a belt pouch. The luminous sack, drawstrings, coins and gem move and disappear together.
- **Raider** — A crimson hood, ivory horns, painted brow and orange-red eyes sit above a wider hunch. Notched leather pauldrons and a chipped iron cleaver with a bone spine extend the silhouette. The grip follows `Hand_R`.

## Rig and runtime checks

Blender 4.5.18 LTS compared the exported joint nodes and rig transform against the originals. Godot 4.7.2 loaded the raw GLBs with `GLTFDocument` at 24 fps. The headless checker reported **0 engine issues and 0 failed checks**. All four have unit root scale, matching bone names, parent indices and rest transforms, exact clip names and matching durations. No embedded lights, external images, unweighted vertices, invalid joint indices or invalid normal lengths were found.

| Rig | Bones | Clips |
|---|---|---|
| Wizard | Root, Pelvis_Cloak, Foot_L, Foot_R, Head, Hat_Mid, Hat_Tip, Arm_R, Staff | Idle, Walk, Cast |
| All goblins | Root, Pelvis, Spine, Head, HoodTip, Shoulder_L, Hand_L, Shoulder_R, Hand_R, MantleTail, Relic, Leg_L, Leg_R | Idle, StumpCrouch, Rummage, ScurryFlee |

The bind-pose minimum Y was 0.0000000 m for every B mesh set. The checker also applied the skin matrices on CPU every two animation frames. Contact stayed within 1 mm of the floor for grounded clips. The airborne stride in ScurryFlee reached 0.05291 m, matching A, and returned to ground.

The wizard keeps the `Pelvis_Cloak` backpack mount and the `Cloak`, `Eye` and `Crystal` material hooks. Each goblin keeps `GoblinBody`, `GoblinGlow` and `GoblinRelic`. Hiding the relic left the body visible in Godot.

**Integration caveat** — The existing A costume code in `_dress_kinds()` recolors goblins, overrides their glow and adds separate accessories. Skip those overrides and attachments for B to avoid duplicate props and preserve the painted materials. Toggle the thief’s `GoblinRelic` for carried loot. The comparison shows it on the thief only. The gameplay switch, live backpack and in-game shading were outside this asset check.

## Visual review and reproducibility

The plate uses the reimported GLBs in bind pose, Cycles CPU, 16 samples, identical warm key and blue rim lights, a 9° camera elevation and 471 pixels per meter. All front views use 15° azimuth. Both wizard rear views use 195°. Inspection of the final PNG found complete silhouettes, clear margins around the weapon and staff, and no visible clipping or inverted faces in the pictured views.

Run from the project root. The builder uses the original scripts’ definitions without running their output routines. The stitch helper uses the local Python launcher and Pillow.

```powershell
powershell -ExecutionPolicy Bypass -File game/diorama/tools/run_blender.ps1 game/cozy_lab/tools/blender_v2/build_chars_goblins_v2.py -TimeoutSeconds 1200
godot --headless --path game --script res://cozy_lab/tools/blender_v2/check_ab_01.gd
```

SHA-256 checks before and after the build matched for both originals.

| Original | SHA-256 |
|---|---|
| wizard.glb | `373E50607FFDBDCC5FDF024F21C6D2BDF239745307E7A564601371D007345E5D` |
| root_goblin.glb | `E7B1857941CE89601470B265039CAFD203023547C31DB39E62EA68901404967B` |
