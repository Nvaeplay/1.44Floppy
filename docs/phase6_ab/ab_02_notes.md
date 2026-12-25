# 02 · Oracles of the Bastion and Sanctuary workshops

[Open the 2,400 × 1,920 Cycles comparison](ab_02_guards_oracles_sanctuary.png)

**Recommendation.** Use B for the Sanctuary and the Floor III Oracle in the Cozy Lab. Try the Warden at the gate before adopting him for patrols. His wide axe reads clearly head-on, but its shorter shaft changes the apparent reach of the original attack. Keep A available for comparison.

## Measured deliverables

Godot 4.7.2 loaded each GLB directly with GLTFDocument. The check measured every transformed vertex at rest, including the weapon and floating ornaments. Dimensions are width × height × depth in metres, using Godot X × Y × Z. All five models touch Y = 0, face +Z and contain zero lights. Each embeds a 512 × 512 base-color atlas and a second 512 × 512 texture with roughness in green and metallic in blue.

| File | Triangles | X × Y × Z (m) | Bytes |
|---|---:|---|---:|
| [oracle_warden_v2.glb](../../game/cozy_lab/assets/models_v2/oracle_warden_v2.glb) | 3,906 | 1.258 × 1.897 × 0.718996 | 538,496 |
| [oracle_scholar_v2.glb](../../game/cozy_lab/assets/models_v2/oracle_scholar_v2.glb) | 4,632 | 0.949186 × 1.966 × 1.091860 | 609,504 |
| [sanctuary_tailor_stall.glb](../../game/cozy_lab/assets/models_v2/sanctuary_tailor_stall.glb) | 5,328 | 2.800 × 2.699929 × 1.815 | 622,728 |
| [sanctuary_alchemy_cauldron.glb](../../game/cozy_lab/assets/models_v2/sanctuary_alchemy_cauldron.glb) | 4,380 | 2.029001 × 2.101556 × 1.943567 | 573,532 |
| [sanctuary_spell_lectern.glb](../../game/cozy_lab/assets/models_v2/sanctuary_spell_lectern.glb) | 3,462 | 1.596 × 2.300 × 1.596 | 543,072 |
| **Total** | **21,708** | | **2,887,332** |

These five source GLBs alone exceed the 1,747,560-byte jam limit. Keep them in the separate Cozy Lab art study. No shipping files changed.

## Design review

- **Warden.** A has a slim upright profile and an exceptionally long polearm. B uses overlapping tassets, a swept crimson plume and a dark visor frame to keep the face distinct against silver armour. The crest reaches 1.852 m and the spear tip reaches 1.897 m. The weapon sits outside the body footprint. Retain the existing gameplay collision radius. For state changes, override the material on `VisorGlow` per instance, including emission, so the halberd jewel and other guards keep their own colors. Parent the visor to the moving head and the weapon to the arm while preserving their initial transforms if adapting A's procedural motion.
- **Oracle.** A's plain gold wheel and pale stole remain easy to recognize at a distance. B repeats the Warden’s star across the tall cowl, double aureole and embroidered panels. The eyes are finer than A's band. Preserve the dark face opening when adjusting exposure. Move `OrbGlow` as a unit around its local rest position (0, 1.216, 0.492) to keep the orbit and moon together.
- **Tailor.** The scalloped plum awning and crossed needles identify the station from the plaza. All three satchels read from the front. At an oblique angle the lantern can overlap the right pack, so aim the counter toward approaching players.
- **Herbalist.** The open space beneath the drying bough separates the floating bubbles from the herb bunches. The warm fire and cool liquid distinguish the kettle at a glance. Keep bloom modest to preserve the mint surface and the small glass vials. The bubbles are modeled in place.
- **Lectern.** The steep pages expose both the constellation and compass. The floating cyan diamond carries the silhouette when the page marks become too small to read. Animate `FocusRing` around (0, 1.882, −0.238). The imported two-second `Animation` clip drives the four candle flames only. Enable looping and playback in the host if desired.

## Evidence and reproduction

The plate uses the plain Warden and first Oracle from the existing procedural builders. A headless helper streams their geometry and vertex colors without saving either scene. Both versions use the same Cycles studio within each pair, with approximate A shaders and a common scale per pair. The A spear butt extends below the foot plane. The stations are framed individually. The studio lights, floor shadows and glow treatment belong only to the illustration.

The headless check passed all triangle bands, exact bounds within 0.00001 m, ground alignment, embedded maps, emission hooks, lights and candle track checks. The final sheet was visually inspected. Live gameplay, patrol animation, hover motion, state tinting and in-engine bloom remain untested.

From the project root, with Blender 4.5.18 LTS, Godot 4.7.2 and Python with Pillow and NumPy available, run

```powershell
powershell -ExecutionPolicy Bypass -File K:\Data\Code\Claude\1.44Floppy\game\diorama\tools\run_blender.ps1 game\cozy_lab\tools\blender_v2\build_guards_sanctuary_v2.py -TimeoutSeconds 900
Godot_v4.7.2-stable_win64_console.exe --headless --path game --script res://cozy_lab/tools/blender_v2/check_ab_02.gd
```

The default build exports all five models and renders the comparison. Set `AB02_MODE` to `mesh` for export only or `plate` to render the existing GLBs.
