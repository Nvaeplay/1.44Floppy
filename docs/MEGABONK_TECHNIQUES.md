# Megabonk Video — Extracted Game-Development Notes

**Source:** Dani / Vedinad, *I Secretly Made a Viral Game* (`https://youtu.be/-sGBeJfB8MU`), extracted from English captions on 2026-12-24.

## Scope Note

We are **not** adopting *Megabonk*'s art style. *1.44 Floppy* keeps its locked **purple/cobalt/amber isometric pixel-3D wizard diorama** aesthetic. This note archives only the transferable **animation, world-generation, movement, and crowd-mechanics techniques** relevant to Godot 4.7.2.

---

## 1. Stop-Motion / Stepped-Keyframe Character Animation (`[00:07:06]–[00:07:23]`)

- **From the video:** After authoring standard run, jump, and idle animations, Dani shifts them into a choppy, low-FPS stop-motion look *"by duplicating the keyframes"* so poses hold flat before jumping abruptly to the next key pose.
- **Godot 4.7.2 mapping:**
  - Use `Animation.INTERPOLATION_NEAREST` on skeletal/node animation tracks to hold poses constant without linear blending.
  - Matches our existing stepped `pose_fps` clock (`12 / 15 / 60 fps`) in `game/rig_bench/scripts/rig_b_illustrated_3d.gd`, which pairs naturally with compact hobbit pigeon head-bob kinematics (important: step the root/foot pose consistently to prevent foot skating at 12 fps).

## 2. Procedural 3D Terraced World Generation (`[00:08:40]–[00:09:36]`, `[00:26:33]`)

Pipeline described in the transcript:
1. **Guaranteed critical path (`[00:08:46]`):** Start with a 2D tile grid and run simple pathfinding from **A to B** so connectivity is guaranteed before terrain gets sculpted.
2. **Discrete elevation steps (`[00:08:51]`):** Extrude the grid into 3D by allowing each tile to step **up, down, or straight** (terraced plateaus + connecting ramps).
3. **Cliff wall / skirt fill (`[00:09:02]`):** Fill vertical walls between neighboring tiles of differing elevation. Manually special-casing every case took Dani *"2 weeks"* — in Godot, solve this systematically via **Marching Squares / elevation-bitmask autotiling** or **Wave Function Collapse (WFC)** socket constraints.
4. **Prop & landmark scatter (`[00:09:28]`, `[00:19:05]`, `[00:20:04]`):** Populate trees, rocks, chests, shrines, and interactables afterward using **Poisson-disc sampling** with a critical-path exclusion mask so props never clump or block the route.
5. **Alternate continuous biome (`[00:26:33]`):** Later desert map switched from terraced blocks to **smooth continuous terrain** (useful option only if a later zone deliberately departs from faceted cliffs).

## 3. Traversal & Movement Feel (`[00:03:39]`, `[00:11:58]`, `[00:25:16]–[00:25:38]`)

- Physics/momentum-driven controller reused from earlier projects; added bunny-hopping momentum (`[00:11:58]`).
- Walking down ramps felt sluggish (`[00:25:16]`), solved by adding a **downhill slope-sliding mechanic** so elevation changes become fast, satisfying traversal tools rather than drag.

## 4. Enemy Verticality & Crowd Scaling (`[00:04:24]–[00:05:38]`, `[00:09:41]–[00:10:08]`)

- **Wall climbing (`[00:09:41]–[00:10:08]`):** Instead of letting enemies get stuck at terraced cliffs (letting players camp safely on ledges), enemies detect adjacent walls and **climb** vertically (which incidentally let them climb on top of one another as an emergent quirk).
- **Mass-enemy optimization (`[00:05:17]–[00:05:33]`):**
  - Keep the **collision matrix** as simple as possible.
  - Tick all enemies inside a **centralized enemy manager** instead of per-entity overhead.
  - Apply an **anti-clumping separation steering** force so enemies spread cleanly instead of piling into dense, expensive physics collisions.

---

## 5. Transfer Plan for *1.44 Floppy*

| Technique | Status |
|---|---|
| Stepped keyframes / constant hold poses (`~7:15`) | **Adopt now** — already prototyped in `rig_b_illustrated_3d.gd` (`12 / 15 / 60 fps`), tighten with compact hobbit steps |
| Critical-path-first A→B grid + discrete terraces (`up/down/flat`) | **Adopt** — pairs naturally with our purple faceted-cliff isometric aesthetic (keep elevation rising northward for camera readability) |
| Marching Squares / WFC cliff-skirt autotiling | **Adopt** — eliminates the 2-week manual wall-stitching pain Dani hit |
| Poisson-disc tree/crystal/rock scatter with path setbacks | **Adopt** — keeps winding paths & overlooks readable |
| Downhill slope slide / `floor_max_angle` tuning | **Adopt lightly** — tune for cozy hobbit traversal without breaking puzzle pacing |
| Centralized separation-steered manager & wall-climbing | **Defer / optional** — only add if later stages use swarms rather than tactical wizard puzzles |
