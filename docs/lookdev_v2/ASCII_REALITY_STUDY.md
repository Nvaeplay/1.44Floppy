# ASCII Reality Study

[Woodland Waystone concept plate](concepts/sol_09_ascii_bleed_study.png)

Painted bark, amethyst stone, and moss carry the scene at rest. Code first appears as a few embers at a damaged edge, gathers in thin rings at a Waystone threshold, and slips out of a relic chest at the lid seam. The wizard’s spell leaves a brief cyan and gold trail.

## Godot shader restraint

1. **Author the dissolve mask.** Paint a local mask along selected bark fractures, masonry edges, and relic seams. Use object-space noise to scallop a narrow transition band. Keep at least 85% of the affected tree and wall patch solid, and preserve their silhouettes even at peak Reveal.
2. **Use a fixed monospace atlas.** Use `@ # % * + : ; 0 1 / \` at fractures and thresholds. Place the portal glyphs in two sparse rings and use `* + : 0 1` for the short spell wake. Seed glyph selection by cell or particle so symbols drift and fade without changing every frame.
3. **Keep amber as the scene light.** Retain midnight indigo `#120A2E` shadows, cobalt `#1448E8` water, and broad amber `#FFC828` lantern pools. Use cyan `#24C8FF` and orchid `#EE8BFF` at fractures, with violet in the falloff. Add emerald `#68FFAE` and amber-gold at thresholds. Cap glyph emission and bloom so the marks stay crisp and the lanterns still light the scene.
4. **Ramp density inside the same masks.** Leave ordinary surfaces quiet at rest. Increase glyph density and opacity locally near anomalies, portals, and relics. Let `Tab` Reveal briefly amplify eligible marks with an eased rise and fall. Take the stronger of proximity and Reveal so their overlap respects the same emission and coverage limits.
