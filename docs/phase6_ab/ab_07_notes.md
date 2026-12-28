# A7 · Satchel and Sanctuary icons, Version B

44 transparent 128 × 128 RGBA paintings in `game/cozy_lab/assets/icons/`. The 37 keys from `cozy_economy.gd` map directly to filenames with the .png extension. The remaining seven are spell_arcane_bolt, spell_aether_surge, spell_arcane_aegis, spell_phase_blink, spell_aether_snare, spell_starlight_nova and ui_safe_pocket.

[Contact sheet](ab_07_item_icons.png) pairs each full-size painting with its 48 px reduction. Labels appear only on the sheet. Review covered every tile. The final pass raised the trail elixir fill and detailed the cipher seal.

Run `python game/cozy_lab/tools/render_item_icons.py` from the repository root with Pillow and NumPy installed. The renderer uses seeded grain, hand-defined contours, four-stop paint ramps, ink edges and 4× supersampling.

Verified exact filename coverage, distinct image pixels, RGBA dimensions, at least 14 px of margin and centering within one pixel at an alpha threshold of 100. No game launch or UI integration was performed. The existing geometric Version A remains untouched. The UI owner can load Version B by ID and retain Version A for missing textures.
