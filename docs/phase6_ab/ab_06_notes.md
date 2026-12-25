# 06 · Oracle’s Bastion on the spur

[Open the six-view Cycles plate](ab_06_mountainside_castle.png) · [Model directory](../../game/cozy_lab/assets/models_v2/)

## Reading the design

A has a continuous roof and a level cornice around a 20 × 16 m plan. B steps up from the open southwest court through the rose-window gatehouse to a higher choir and crossing lantern. Slate skirts bend off axis, half arches bridge the cliff piers to the walls, and angular amethyst outcrops continue into the perimeter alcoves. The three principal watchtower tips are at world Y 14, 18 and 21 m. The crossing reaches 22 m.

The reference is Git tag **v0.4-extraction-loop**. In the tagged [cozy_regions.gd](../../game/cozy_lab/scripts/cozy_regions.gd), FORTRESS runs from the gatehouse at (11.3, 1.98, −12.3) between two differently turned towers to the keep at (24.4, 5, −24.4). COURT is turned −45° around (12.3, −13.3). SPUR is in [cozy_horizon.gd](../../game/cozy_lab/scripts/cozy_horizon.gd), centred on (24.4, −24.4) at Y 5.7. B carries that diagonal rise into the Phase 5 plan. Rotating the entire new shell by −45° would move the doors off their gameplay anchors.

## Placement and cutaway

Use Godot metres, +X east, +Z south, +Y up. Instantiate **both large scenes at world (18, 2, −20), identity basis, scale 1**. If their parent is already there, use local zero. All mesh-node transforms are baked. Floor heights are local 0, 4.2, 8.4 and world 2, 6.2, 10.4. The main shell fits local X [−13,13], Z [−11,10], Y [−2,20]. The playable rectangle remains local X [−10,10], Z [−8,8].

| File | Triangles | Mesh names and counts |
|---|---:|---|
| [castle_mountain_envelope_v2.glb](../../game/cozy_lab/assets/models_v2/castle_mountain_envelope_v2.glb) | 13,833 | EnvFloor1Rock 3,308 · EnvFloor2Rock 3,536 · EnvFloor3Spire 6,989 |
| [castle_rock_interior_v2.glb](../../game/cozy_lab/assets/models_v2/castle_rock_interior_v2.glb) | 6,716 | IntRockF1 1,936 · IntRockF2 2,242 · IntRockF3 2,538 |
| [castle_cliff_turret_v2.glb](../../game/cozy_lab/assets/models_v2/castle_cliff_turret_v2.glb) | 2,558 | CragFoot · WatchLantern |
| [castle_balcony_overhang_v2.glb](../../game/cozy_lab/assets/models_v2/castle_balcony_overhang_v2.glb) | 1,824 | CorbelDeck · TrefoilRail · IronSconces |

**24,931 triangles** for one of each. Embedded 512² painted base colours and packed roughness/metallic maps on stone, rock and slate where used. The glass and sconces use emissive materials. There are no light nodes, scripts, colliders, walkable slabs, stairs or navigation meshes in these files.

Use the B envelope in place of the procedural exterior, decorative buttresses and roof. Keep the gameplay slabs, stair holes, room partitions, furnishings, triggers and traversal logic separate. Overlaying the complete A shell will obstruct passages and cause intersecting surfaces. Keep the SW parapet from just one version.

| Camera state | Visible envelope meshes | Visible rock meshes |
|---|---|---|
| Outside or first person | All | All |
| Overhead F1 | EnvFloor1Rock | IntRockF1 |
| Overhead F2 | EnvFloor1Rock, EnvFloor2Rock | IntRockF1, IntRockF2 |
| Overhead F3 | EnvFloor1Rock, EnvFloor2Rock | All |

The envelope splits at local Y 4.2 and 8.4, including diagonals. **EnvFloor3Spire contains the entire upper shell and roof.** Hide it for F3 overhead and retain a separate low gameplay parapet if needed. Each storey is a single mesh. For a view that also drops only the camera-facing wall, use a camera-side material clip on the active layer or hide that layer. Hide the independent turret and balcony for the overhead cut.

## Keep these routes open

Every passage below clears a continuous rectangle 3.6 m wide × 3.4 m high through both B meshes. Dimensions are measured at floor level. The southwest entry follows the centre of the Phase 5 inner battlement door.

| Opening | Local centre (X,Y,Z) | World centre (X,Y,Z) | Tested local depth |
|---|---|---|---|
| Grand entrance | (−3,0,8) | (15,2,−12) | Z 6.9 to 10.1 |
| Cloister | (10,0,2) | (28,2,−18) | X 8.9 to 13.1 |
| Postern | (0,0,−8) | (18,2,−28) | Z −11.1 to −6.9 |
| Skybridge | (0,4.2,−8) | (18,6.2,−28) | Z −11.1 to −6.9 |
| Overlook | (−5.8,8.4,5) | (12.2,10.4,−15) | Z 3.98 to 7.71 |

**Gameplay integration is still required.** In [cozy_castle.gd](../../game/cozy_lab/scripts/cozy_castle.gd), the old north openings are 2.4 m wide, east 2.6 m and overlook 2.2 m. Even the 3.6 m south arch narrows above its spring. Recut the old solids and arch infill to the full rectangular clearance. The original ramp has just 2.4 m between parapets. Check the sloped skybridge approach and headroom below it separately. Keep terrain below the slabs inside the footprint and out of these five approach volumes. Blend the exposed foundation down to world Y 0 outside the threshold paths.

### Carving and navigation

- Preserve both spiral drums with radius 2.45 m around local XZ (−7,5) on F1–2 and (7,−5) on F2–3. The SW stair ends below the F3 loggia. Keep radius 3 m clear around the dais at local (0,0).
- Interior stone stays outside the central local rectangle X [−8.34,8.34], Z [−6.35,6.35]. That guarantee applies to the art, independent of room partitions and furniture. Use short convex shapes around the projecting feet, leaving the recessed centres usable. Trace the ankle and shoulder silhouettes separately. Exclude overhead ribs, glowing glass and moss lips from the walking blockers.
- F1 and F2–3 share west bay centres at local Z −4.65 and −0.21, a north bay centred at X −5.87, a southeast bay at Z 5.9 and a south bay at X 4.54. F2–3 add the east alcove near Z 0. The F2 violet fault marks the inside of the hidden room on its east face. Preserve the bookshelf passage on its west side. F3 adds gold vault ribs. Fit beds, wall shelving and chests between shoulders and check their interaction radii in game. Re-anchor the old wall sconces and banners after widening the doors. The comparison retains the original fixture positions, so a north sconce hangs over the wider opening.
- The turret foot is local Y 0 and the tip is Y 13.5. The proof uses local offset (−11.12,−1,−8.46), world (6.88,1,−28.46), with the foot sunk into the ridge. Allow approximately 2.5 m on each horizontal axis.
- The balcony attaches at the centre of the back edge, local Y 0 at deck level and Z 0 at the wall. It projects +Z 2.34 m, spans X ±2.45 m and extends Y −1.96 to +2.43. The proof uses local (2.86,8.4,8.61), world (20.86,10.4,−11.39), yaw 0. For east, north or west mounts use +90°, 180° or −90°. The example is scenic. Add a door, deck and rail solids before making it traversable.

## Verification and reproduction

Blender 4.5.18 LTS rendered paired orthographic Cycles views with matched lights. A uses the original procedural batches streamed from Godot with Blender material swatches in place of the game shaders. B uses the exported GLBs, neutral slab stand-ins and shared ground-floor fixtures. The comparison omits terrain, characters, ramp and the game lighting system.

Godot 4.7.2 headless loaded all four raw GLBs with zero errors and zero lights. The [checker](../../game/cozy_lab/tools/blender_v2/check_ab_06.gd) checks names, layer heights, transforms, budgets, embedded maps and triangle bounds against the routes, including both example accessory placements. It allows 0.5 mm at the horizontal floor seams. This is a geometry test. Gameplay collision, navigation, furniture fit and live camera behaviour remain unverified.

From the repository root, the [builder](../../game/cozy_lab/tools/blender_v2/build_mountainside_castle_v2.py) pipes renders to the [Pillow compositor](../../game/cozy_lab/tools/blender_v2/stitch_ab_06.py). Set A6_MODE to build for models only or proof for the sheet only. The default runs both.

```powershell
$env:A6_PYTHON = (Get-Command python.exe | Select-Object -First 1).Source
$env:A6_GODOT = (Get-Command Godot_v4.7.2-stable_win64_console.exe).Source
$env:A6_SAMPLES = 20
powershell -ExecutionPolicy Bypass -File game/diorama/tools/run_blender.ps1 game/cozy_lab/tools/blender_v2/build_mountainside_castle_v2.py -TimeoutSeconds 600
godot --headless --path game --script res://cozy_lab/tools/blender_v2/check_ab_06.gd
```
