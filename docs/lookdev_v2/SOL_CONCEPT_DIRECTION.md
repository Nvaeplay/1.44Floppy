# 1.44 Floppy · Core concept and art direction

World scale comes from the cobalt river below the Grand Gothic Castle, violet jungle enclosing the province, and the carved Waystone Gateway. Inside a Legendary zone, keep that same world at arm's length. The wizard's felt brim and carved staff frame an amber-lit threat. Beneath the stone, the Corruption Storm and `Tab` Reveal expose the ancient machinery in the seams.

| Surface or signal | Palette |
| --- | --- |
| Shadow and stone | Midnight indigo `#120A2E`, amethyst `#543987` |
| Bark and canopy | Plum `#4D2442`, violet-magenta `#9E29E8` and `#EE8BFF` |
| Water and spell light | Cobalt `#1448E8`, ice-cyan `#24C8FF` |
| Fire and imminent threat | Amber `#FFC828` and `#F27410`, crimson `#FF1838` |
| Buried circuitry | Phosphor emerald `#22B86B` and `#68FFAE` |

Use broad painted value groups, selective brush grain and clean carved bevels. Concentrate highlights on shape breaks, such as a blade edge, a buckle or a root turning toward the light. The gameplay, motion and inventory numbers below are first-pass tuning values.

## 1. Legendary zone combat

### First-person framing

Measure against the visible play frame at 16:9, with x from left and y from top. Validate the same protected sightlines at every supported aspect ratio and FOV. The character camera starts at the wizard's eye socket, about 0.95 m above the floor in the blockout. An upright Skeleton Warrior is about 1.65 m before it bends its knees.

| Element | Screen-space budget |
| --- | --- |
| Hat brim | Show the royal-violet underside from x=8–92%, tapering into the top edge. Resting lows at x≈22% and 78% reach y=5%. Keep x=35–65% above y=2%, with a hard y=7% limit across the whole brim during any motion. The scalloped edge carries a thin, muted gold stitch. Give it 1% frame-height idle travel and damp it over 160 ms after a landing or camera handoff. |
| Staff and hand | In idle, place the crystal near x=82%, y=68% and the grip near x=89%, y=91%. Keep the opaque silhouette inside x=69–100%, y=58–100%. Use a fork of gnarled plum wood, stitched dark-leather grip, faceted ice-cyan crystal and a visible fragment of the gold-trimmed sleeve. |
| Combat and interaction lanes | Keep x=35–65%, y=12–80% clear of opaque player geometry, viewmodel bloom and particles. Keep x=30–68%, y=80–95% readable for dropped relics and floor hazards. At peak pose the staff's innermost limit is x=66%. Offset crystal and guard effects accordingly. |

**Staff motion.** Idle breath shifts the wrist by at most 0.7% of frame height on a 3 s cycle. Charge rolls the shaft forward over 240 ms and lifts the crystal toward x=76%, y=58%, tightening two cyan bands into the crystal at full charge. A bolt follows the world aim ray via a brief converging trail. Kick the staff down and outward by about 3% of frame height in 70 ms and settle over the next 150 ms. `Tab` Reveal sends a 320 ms emerald trace from grip to crystal socket, followed by a 1.2 s dim hold in the engraved grooves. Keep the crystal body cyan. Parry rotates the shaft into a diagonal at the right edge over 90 ms, with its far tip stopping at x=66%. Shove extends the grip from that pose and returns in 180 ms. Keep aim stable through these poses. Viewmodel motion and feedback run separately from the world hit and timing logic.

### Threat staging

Give the Skeleton Warrior a long rib cage, wide bow-legged stance, and separated weapon shapes. Use the supplied skeleton study for stance and prop staging. On the approach in Study 2, the raised torch reads on the viewer's left and the notched cutlass on the right. Build the province's own silhouette with asymmetric gravecloth, cracked ivory and worn grave-brass. The torch arm rises and pivots the rib cage before a swing. The cutlass elbow pulls back into open space and the blade catches a cool edge. Hold that wind-up for the first-pass 300 ms telegraph. Stagger a pair in depth so the second warrior's leading arm remains visible past the first warrior's shoulder.

Use amber to model skull, ribs and torch wrist. Use cool cyan from the staff and a vault opening or break in the canopy to pick out the cutlass and outer knee. Leave an indigo gap between torso and blade. In the forest, frame the enemy against a dull violet clearing between roots. In vaults, keep the fight wall matte and stage cyan spill in an alcove. Place fog below the knee so the attack posture survives. Use crimson for the storm and brief hostile accents. Let engraved emerald lines appear locally under Reveal and under active storm corruption.

### Isometric to first-person handoff

In the province, `WASD` moves independently of the mouse aim point. `M` optionally switches movement to left-click ground orders. Read the Legendary threshold from a grounded landmark such as split-crown masonry or a root arch, with the approach and exit both visible.

1. **0–120 ms · Cross the threshold.** Capture world heading, current threat or aim point, and movement vector. Hold the aim anchor in world space while continuing to accept mouse input. A ground-only aim uses the heading from wizard to cursor. With no usable aim point, use the last aim heading. The entrance gives the player time to see the chamber and hear its threats.
2. **120–460 ms · Descend.** Follow a collision-tested, eased arc from the current isometric camera to the wizard's eye. As the camera passes through the character, fade head and torso out before they fill the frame. Match target scale when bridging isometric projection to perspective, then tighten horizontal FOV from a brief 88° to a 76° baseline at 16:9. Converge the world aim anchor toward the reticle with continuous yaw and pitch. Keep an existing movement input continuous in world space through the arc, then blend the movement basis toward first-person yaw over the settling window. Accept new inputs immediately in the current blended basis. In click-move mode, allow the current step to carry through the crossing and release further path following on first-person takeover.
3. **460–650 ms · Settle.** Ease the brim down from above frame into its resting band. Blend in the staff from the existing grip and facing. Lower distant river and wind by roughly 5 dB while bringing hand foley, torch hiss and skeletal footfalls forward. Blend to the shorter stone reflection or muffled forest bed at the threshold. Keep positional emitters at their world coordinates as the listener moves.
4. **Exit.** Unwind the path, reproject the current aim ray to the ground cursor and restore the preferred province movement mode. Keep the threshold state latched through the blend and use separated entry and exit planes to avoid retriggering on a small step.

Test entry with an off-axis attacker, a held strafe, a new mouse aim, and a blocked camera rail. During a blocked arc, shorten the descent path at the collision point while retaining yaw and target tracking. Confirm the player can read the attack throughout and that a swing already in progress keeps its timing.

## 2. Loot-seeking scavengers

All three should read as a fast, low or airborne accent beside the tall humanoid warrior. Give each a distinct movement rhythm and material sound that survives storm ambience.

| Creature | Silhouette and habitat | Scurry → rummage → grab → flee | First-person sound |
| --- | --- | --- | --- |
| **Bone-Prowler Imp** · Barrow imp | Shin-high horizontal wedge, long knuckles, hunched spine and a borrowed jawbone tied across its back. Haunts rubble gaps and crypts. | Scuttles in uneven three-step bursts. Plants its hind feet to rake debris, hooks the relic to its chest, then scrambles sideways under a stone lip. | Three dry claw ticks travel low along the wall. A bone clack precedes a burst of coin rattle on the turn. |
| **Hooded Root-Goblin** · Woodland goblin | Low triangular split hood, leaf mantle and broad root hands. Its profile resembles a gnarled stump when it crouches. | Takes two soft lopes and freezes. Lifts a corner of the lid with one hand, slips the prize under its mantle, then runs bent low between roots. | Leather scrape and a muffled two-note giggle mark the rummage. A loose glass knock follows the carrying hand. |
| **Lantern-Snatcher Sprite** · Will-o'-the-wisp | Thumb-sized, off-center seed lantern on two torn moth wings. It skims above ankle height and lifts to shoulder level only when fleeing. | Hops in shallow arcs. Hovers while it taps a trinket twice, curls its feet around the clasp and zigzags into a side cleft under load. | Dry wing flutter, two distinct glass taps, then a narrow trailing jingle. Place the cue at the body even when the lantern is behind cover. |

**Risk and recovery.** Choose a reachable dropped relic or eligible opened cache outside the wizard's immediate view. One creature claims a prize at a time. If none is available, attempt a satchel nip from the left rear only while the wizard is committed to a charge, recovery or loot interaction. Telegraph the nip with the creature's distinctive cue and a strap tug for at least 600 ms. Turning toward it, stepping clear, or shoving interrupts the grab. A completed grab takes one loose, unpinned item. Protected quest items and equipped gear stay with the player.

On theft, hand off the same loot instance to the creature and place at most three short-lived, non-collectible brass or glass glints along its accessible escape route. Space glints about 2 m apart at turns within the local encounter. Catching, interrupting, or cornering the thief drops the original item. If the chase ends at a burrow, move it into an accessible nearby stash and put the last glint there. Persist that location if the player leaves and re-enters the room during the run. Scavengers avoid warrior swings, favor cover, and flee from direct confrontation. A pursuit costs position and time during extraction.

## 3. Medieval satchels on the wizard

Keep the reference wizard's compact head and torso, crescent cape and royal-violet scalloped hat. Stitch a visible shoulder strap from right shoulder to left hip, anchored at the left waist with a short keeper. Tier 1 hooks onto a narrow cloth sling. At higher tiers a split beneath the left cape edge lets the pack clear the fabric. Route the strap away from the upper-back crescent and reserve the right side for the staff. Build the gear from stitched cloth, hide, lacing, toggles and hammered metal.

| Tier | Iso silhouette and construction | Flap, body and fill cues | Slots / weight units |
| --- | --- | --- | --- |
| **1 · Patched Burlap Herb-Pouch** | Narrow teardrop on a cloth sling, irregular purple patch, gathered neck and drawcord. About 25% of torso width at the hip. | Empty cloth folds flat. The full pouch rounds at the base and pulls the drawcord downward. | 6 / 8 |
| **2 · Weathered Leather Messenger Satchel** | Wide soft rectangle, curved flap and single horn toggle. About 40% of torso width. | Empty corners curl inward. Full gussets show a broad profile with the toggle strap drawn taut. | 9 / 12 |
| **3 · Buckled Archivist's Scroll-Satchel** | Squared oxblood leather with two brass buckles, taller back panel and a side sleeve with a visible scroll end. About 55% of torso width. | Empty flap overlaps the collapsed gusset. Full bulk pulls the bottom square and lifts the flap corners. | 12 / 17 |
| **4 · Runed Reliquary Field Pack** | Rounded twin-lobed leather body, twin keepers and a carved amethyst seam guard, slung at the rear hip. About 65% of torso width. | Full lobes broaden around the rigid guard. Reveal traces a faint emerald line in its seams, then fades. | 16 / 23 |

Each stack or object uses one slot and draws its combined weight from the bag cap. Set fill from the larger of used-slot and used-weight fractions, with three stable silhouettes at under 25%, 25–74%, and 75–100%. The heavier of the visible contents drives sway damping. Treat capacities as provisional and test whether one heavy relic still leaves meaningful room for supplies.

Drive bag motion off the wizard's pigeon-bob gait. Start with a critically damped shoulder anchor, then let the bag body lag a footfall by roughly 70 ms at Tier 1 or 120 ms at Tier 4. Limit pendulum swing to 12° on an empty pouch and 5° on the loaded field pack. Use one extra hinge for strap tail, toggle or scroll case. Each can tap its stop once at the end of a sprint. Clip-test on turns, steps and crouches. At standard isometric zoom, test all four in flat grayscale at eight headings. At minimum the bag-side three-quarter angle must separate teardrop, rectangle, scroll tube and twin-lobed pack by outline alone.

## 4. Folklore loot tiers

Rarity reads first through construction, then edge color and one pickup chime. Give each silhouette a characteristic outer shape and reserve highlights for that shape's breaks. Glow grades run from 0 (reflective edge) to 4 (one contained pulse). World pickup glow should stay dimmer than the nearby actionable torch or threat rim. Keep the five tiers distinguishable with all emissive effects disabled.

| Tier | Color cue | Finish and wear | Glow | Pickup chime | Typical zone risk |
| --- | --- | --- | --- | --- | --- |
| **Common** | Slate grey `#A7A6AC` | Matte fiber, raw ash, dull iron, chipped blunt edges and rough patching | 0 · reflective edge | One dry iron tap | Roadside, low |
| **Uncommon** | Moss `#8EA957` | Waxed bindings, brushed copper, irregular field repairs and softened corners | 1 · slight edge sheen | Muted horn or wood click | Forest edge, guarded |
| **Rare** | Cobalt `#1448E8` | Blued metal, dyed hide, polished bevels with dark grime in recesses | 2 · narrow steady rim | Short struck glass tone | Ruins and inner trails, high |
| **Epic** | Orchid `#EE8BFF` | Blackened silver, cut amethyst and layered inlay with rubbing on high points | 3 · slow rim swell | Two close, airy bell taps | Vault approach, severe |
| **Legendary** | Warm ivory-gold `#FFC828` edge with pale highlights | Hand-burnished old gold, dense amethyst and deliberately fractured inlay | 4 · contained gold pulse on pickup. Inspection or Reveal lights the cracks. | Low bell attack with a short crystalline overtone | Deep vault and corrupted treeline, extreme |

### Construction by loot family

| Family | Common | Uncommon | Rare | Epic | Legendary |
| --- | --- | --- | --- | --- | --- |
| **Cloaks** | Ragged wool triangle and pin | Moss-lined split hem with waxed leather clasp | Cobalt half-circle, two silver shoulder tabs | Scalloped amethyst mantle with a double collar and rubbed silver braid | Heavy crescent mantle with an interrupted gilt border. Traces follow the split clasp. |
| **Staves and weapons** | Straight ash shaft or squat chipped iron blade | Forked ash charm staff or hooked copper-edged blade with twine grip | Cobalt crystal prongs or blue steel blade with twin quillons | Open crescent head or broad silver guard tipped in amethyst | Cleft crown around a suspended core or cracked gilt blade spine. The original wood and metal surround the hidden trace. |
| **Spellbooks and grimoires** | Soft calfskin folio, single cord, bent pages | Taller waxed-hide book with an exposed wooden spine | Wide cobalt bestiary with two corner plates and a clasp | Offset double cover with thick silver hinges and violet-edged pages | Hinged amethyst codex split down its gilt spine. A trace turns a corner beneath the broken spine plates. |
| **Scrolls** | Uneven paper roll tied with flax | Wax-capped vellum with a reed core | Twin-capped lapis scroll tube with rubbed enamel | Orchid-edged scroll held by an open silver crescent cage | Two nested parchment rolls in a cracked gilt keeper. Reveal travels beneath the keeper's seal. |
| **Folklore relics** | Blunt iron pilgrim bell with pitted loop | Knotted river-stone charm with copper frame | Cobalt mirror disk with three rubbed silver teeth | Hollow moon-bone idol in a cut amethyst cradle | Fractured crown reliquary with amethyst teeth and a single cyan node beneath the inner break. |

Legendary loot defaults to old gold and matte amethyst in torchlight. On inspection or `Tab` Reveal, emerge from an existing seam with a short right-angle phosphor path and one ice-cyan endpoint. Let the path travel under several intact islands of material so the object still reads as crown, cloak or book. Moss-colored Uncommon trim remains diffuse. Ember and crimson accents track storm intensity independently of rarity. Use a brief close-range inspection sound distinct from pickup and actor cues.

### Asset production and review

Share one wizard skeleton, base cloak and modular satchel rig. Reuse trim sheets for cloth, leather and hardware, with packed wear and emissive masks. Use a small set of reusable mesh families, exchange silhouette-defining parts first, and change dyes and finishes in material instances. The close-view staff and hand get the strongest texel density. Test all else at intended gameplay distance before increasing textures. Share reveal and rarity materials across zone props and loot. Profile compressed cooked output against a 20–22 GB install target and 30 GB cap. Keep the concept plates and paint sources out of the game build.

## 5. Ready-to-render prompts

Attach [01_env_river_castle.jpg](concepts/01_env_river_castle.jpg) first for province architecture, violet jungle, cobalt atmosphere and brushwork. Attach [03_extraction_storm.jpg](concepts/03_extraction_storm.jpg) second for the wizard, crystal staff, amber flame and ancient circuits under storm-lit amethyst. Both are reference inputs for new illustrations.

The native image tool delivered two near-16:9 concept plates at 1672 × 941. [Treeline combat](concepts/sol_02_legendary_treeline.png) captures the enemy spacing, creature silhouette and vault depth. The crystal rises above the specified combat envelope. [Loot and satchel overview](concepts/sol_04_05_loot_and_satchels.png) pairs the five pedestal subjects with four bag profiles. Its shared pedestal glow, carried poses and single angle are illustrative. Use the framing, rarity and turnaround specs below for production.

### Study 2 · First-Person Legendary Treeline Combat

> Create a 16:9 first-person game concept still, hand-painted stylized 3D with broad matte brushwork, clean bevels and carved material edges. Match the plum roots, cobalt air and violet canopy of 01_env_river_castle.jpg and the gold-stitched royal-violet wizard hat, amber flame and hidden phosphor seams of 03_extraction_storm.jpg. At the wizard's eye level, show a path through gnarled violet jungle into a broken Gothic arch. The scalloped felt brim grazes the top 5%, with the center scallop above 2% from top. At lower right the wizard's violet cuff and gloved staff hand raise forked plum wood and a faceted cyan crystal. Keep all of the staff below 58% of frame height from top and right of the inner two-thirds. Keep the center opening clear. Place two original slender skeleton sentries with bow-legged stances at staggered depths. Show an amber torch on the leading sentry's screen-left side and a notched cutlass with cyan edge on its screen-right. Leave dark space behind both weapons. Put a low triangular hooded root-goblin at far left reaching for a dropped brass relic. In the distance a split-crown altar shows thin emerald cracks and one cyan node within amethyst masonry. Add ground mist below the knee and a single distant crimson storm flash. No HUD, text, border or watermark.

### Study 4 · Five-Tier Folklore Loot Pedestal Lineup

> Create a 16:9 shippable concept reference sheet with exactly five evenly spaced loot pedestals in one wide row. Match the brushed bevels, amethyst stone, indigo fog and cobalt air of 01_env_river_castle.jpg, and the opposing amber and cyan lights in 03_extraction_storm.jpg. Use identical matte, unlit stone plinths with clear silhouette separation. From left to right, show Common as a pitted iron pilgrim bell with a dull grey reflection, Uncommon as a forked ash charm staff with moss-colored bindings, Rare as a cobalt bestiary with two silver corner plates, Epic as a rolled storm scroll suspended in an open orchid-silver crescent cage, and Legendary as a fractured antique-gold crown reliquary with cut amethyst teeth. Increase edge light in five distinct steps. Show a thin emerald trace and tiny cyan endpoint inside the Legendary crack as an inspection moment. Keep the other pedestal surfaces and the air free of circuitry. Crop wide with room around each item, hold the same scale and camera height for comparisons, and keep wear visible on the high points. No labels, framing ornaments, logos or interface.

### Study 5 · Wizard Medieval Satchel Progression

> Create a 16:9 painted stylized-3D turnaround sheet with four equally spaced columns and two rows, eight small figures total. Match the compact wizard of 03_extraction_storm.jpg exactly in outfit: floppy royal-violet scalloped hat with brass band, crescent-and-star violet cloak and gold trim, short boots and compact limbs. Use the weathered matte brushwork and amethyst-indigo tones from 01_env_river_castle.jpg. Top row shows a front three-quarter angle from the bag side, bottom row a matching rear three-quarter angle from the same side. Hold pose, scale, eyeline and lighting constant, full figures visible in each cell, with a relaxed empty right hand. Each bag hangs from right shoulder to left hip and leaves the upper-back gold crescent clear. Left to right: a patched teardrop burlap herb pouch on a narrow sling, a broad worn leather messenger with one toggle, a taller buckled archivist's satchel with two visible brass buckles and a scroll tube, then a twin-lobed leather reliquary field pack with an amethyst seam guard. Show a faint emerald Reveal line only in the final bag's guard seam. Keep cloth folds broad, leather scuffed at contact points, and silhouettes distinct under soft amber bounce and thin cyan rim. Uniform subdued indigo backdrop, no text, modern fasteners or tactical gear.
