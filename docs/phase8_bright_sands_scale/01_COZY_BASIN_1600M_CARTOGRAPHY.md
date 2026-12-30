# 1.44 Floppy: The Cozy Moonlit Basin at 1,600 m

> **Phase 8 cartography spec, Map Architect 1, 2026-12-30. Design proposal; nothing here is built in Godot yet.**
> Grounded in `GAME_DESIGN_SPEC.md` section 3, `WORLD_ARCHITECTURE_PRINCIPLES.md` and `game/cozy_lab/scripts/cozy_layout.gd`.

![Map](map_1600m_topographic.png)

| | |
|---|---|
| Playable square | 1,600 m x 1,600 m, `x` and `z` from -800 to +800, 2.56 km² |
| Axes | +X east, +Z south, height 0 near Sanctuary's court (same as `cozy_layout.gd`) |
| Relief | -24 m (floor of the Rift) to about 215 m (north rim). The citadel's mountain tops out at 205 m |
| Walkable | About 2.28 km² (89%): dry, and no steeper than the game's `MAX_SLOPE` of 0.9 |
| Source of the numbers | `game/cozy_lab/tools/render_1600m_map.py`. Its tables are the layout; edit them there first |
| Map scale | 1 pixel = 1 metre. World `(x, z)` is pixel `(864 + x, 976 + z)` |

**How far to trust the numbers.** Coordinates, radii, tiers and heights at hubs are design decisions. Lengths, times, grades and sightlines are measured on the script's sketch heightfield. They will shift when the real terrain is sculpted, so measure again then.

---

## 1. Cozy at scale

A big map feels empty when you can see all of it and nothing in it is for you. This basin is large to cross but small to stand in. A wizard is always in a room-sized place, can see one warm thing to walk to, and can see one tall thing to steer by.

### The five rules

1. **The pocket is the unit, not the region.** A pocket is a clearing, bend or yard 45 to 80 m across, closed on most sides by a mossy ridge, twisted trees, a ruin wall or a creek bank. Regions are strings of pockets.
2. **A new threshold about every 20 seconds.** At the 3.2 m/s walk, 60 m takes 19 s. Every 60 m of road should pass through something: a bridge, a leaning tree, a gap in a wall, a bend round a rock.
3. **One warm light ahead.** From any point on a lantern road the next lantern is visible, one every 50 m. On footpaths the promise is weaker: one lit window, campfire or shrine per pocket or the next one along.
4. **One tall thing above.** Six beacons stand over the trees. They tell you where you are without a minimap and make the pockets feel held, not lost.
5. **Big views are earned.** The wide view comes at the top of a climb, never on arrival. Six places are allowed one (section 7).

### What the terrain does, and what it does not

Measured from every 20 m of road, looking all round for a wizard-height target over bare ground:

| Sightline | Share |
|---|---:|
| Median | 72 m |
| 45 m or less | 28% |
| 80 m or less | 58% |
| More than 200 m | 5% |

The folds in the ground do a bit more than half the work. **Trees, walls and rocks must close the other 42%.** Acceptance target once a region is dressed: 90% of sightlines at 80 m or less, except at the six named views.

### The budget this implies

At about 62 m across, the walkable ground holds roughly 750 pockets. They cannot all be hand-made to the same depth:

| Kind | Rough count | Treatment |
|---|---:|---|
| Heart pockets | 16 to 30 | Fully hand-made. The canon set pieces live here |
| Road pockets | about 235 (14.2 km of road and trail, one per 60 m) | Hand-placed from the kit, each with one light and one small story |
| Quiet pockets | the rest | Seeded from rules: trees, a rock, a stream, sometimes a forage. Quiet is fine; bare is not |

### Keeping the canon

- **Set pieces move at 1:1.** The court, Moonlit Bridge, citadel, pier and stone circle keep their built size. The land between them grows, not the props. The citadel is never shrunk or stretched.
- **Bearings hold.** Seen from Sanctuary, each of the seven other canon regions lies within 25 degrees of where it lies now. The script checks this.
- **The citadel's two tunnels keep their offsets from the gate**, so the interior needs no change.
- **Rivers keep their story.** The upper river still falls to a fork beside Sanctuary, the East River still slips under the citadel's foot, and the Fen Brook still runs north.

---

## 2. The sixteen lands

`Height` is the middle 90% of the ground inside the radius. `Hub` is where the roads meet, when it is not the centre.

### The eight canon regions, grown

| # | Region (`id`) | Centre `(x, z)` | Radius | Height (m) | Tier | Cozy signature |
|---:|---|---|---:|---|:---:|---|
| 1 | **Sanctuary Heart** (`sanctuary`) | `(60, 80)` | 75 | -3 to 5 | 1 | Compass hearth, three workshop windows, the river talking under the bridge |
| 2 | **Oracle's Bastion** (`citadel`) | `(150, -155)`, hub `(108, -106)` | 130 | 14 to 125 | 2 | Amber lancet windows stacked up a black mountain; braziers in the gate |
| 3 | **Whispering Root-Hollow** (`root_hollow`) | `(-130, -90)` | 85 | 4 to 20 | 2 | Magenta canopy over giant roots, coin-glints in the burrow mouths |
| 4 | **Sunken Waystone Cove** (`waystone_cove`) | `(-150, 125)`, hub `(-150, 118)` | 75 | -7 to 5 | 1 | A pier, a still pool, blue rune-light on wet cliff |
| 5 | **Emerald Fen** (`emerald_fen`) | `(320, 120)` | 115 | -1 to 12 | 1 | Boardwalks, bulrushes, one tended garden with its lamp lit |
| 6 | **Starlit Moor** (`oracle_highlands`) | `(-110, -400)` | 120 | 41 to 76 | 2 | Standing stones, low heather, the whole sky |
| 7 | **Briarwood Deep & Goblin Hollow** (`briar_deep`) | `(-390, -150)` | 135 | 18 to 33 | 2 | Crimson thorn-trees leaning over the path; goblin cookfires between trunks |
| 8 | **Moonfall Ruins** (`sunken_ruins`) | `(-140, 350)` | 110 | -4 to 2 | 2 | A sunken abbey, candle stubs in the choir, singing from below |

The Bastion is tier 2 at the gate and on the ground floor. **Its third floor plays as tier 3**, in keeping with the locked vertical risk rule.

### The eight frontier lands, new

| # | Region (`id`) | Centre `(x, z)` | Radius | Height (m) | Tier | Cozy signature |
|---:|---|---|---:|---|:---:|---|
| 9 | **Windmill Terrace** (`windmill_terrace`) | `(640, 40)` | 120 | 27 to 55 | 1 | Three creaking mills over stepped barley, flour-dusted windows |
| 10 | **Crystal Cavern Mines** (`crystal_mines`) | `(-560, -510)` | 125 | 49 to 97 | 3 | Timbered adits glowing cyan; a miners' stove somebody keeps lit |
| 11 | **Lantern Harbor** (`lantern_harbor`) | `(80, 640)`, hub `(80, 630)` | 110 | -18 to -2 | 1 | Red roofs, bobbing boat lamps, their doubles in the water |
| 12 | **Alpine Observatory Ridge** (`observatory_ridge`) | `(110, -670)` | 110 | 109 to 184 | 2 | Brass telescope under a slate dome, snow on the sill, cocoa inside |
| 13 | **Sunken Crypts** (`sunken_crypts`) | `(-450, 560)` | 115 | -2 to 11 | 3 | Mossy vaults, green grave-lamps, rows of names still swept clean |
| 14 | **Herbalist Valley** (`herbalist_valley`) | `(480, 480)`, hub `(480, 470)` | 130 | 10 to 23 | 1 | Rows of glowing flowers, drying racks, a moth-lit pond |
| 15 | **Ancient Floppy Badlands** (`floppy_badlands`) | `(-670, 130)` | 125 | 19 to 63 | 3 | Rust-red mesas that are, seen from the arch, stacked disks |
| 16 | **Sector-Zero Rift** (`sector_zero_rift`) | `(600, -580)`, hub `(560, -520)` | 140 | -24 to 160 | 3 | A 90 m obsidian disk over a glyph-lit chasm; one abandoned camp, kettle still warm |

### Why each one is where it is

- **The Rift lies behind the citadel's mountain.** `ORACLE_BASTION_LORE.md` calls the Bastion a firewall. Now it stands between Sanctuary and the thing it holds back.
- **The Fen Brook rises in Herbalist Valley.** Canon already has it flowing north through the fen, so its source had to be south-east.
- **The Mines feed Goblin Hollow.** Briar Beck runs down from the mine hills to the Briarwood, and the Goblin Underway follows it below ground.
- **The Badlands and Crypts share a dead river.** The Unwritten River is a dry bed: a course the Hacker's rewrite deleted.
- **Harbor, Valley and Windmills are the warm side.** The six kindly lands run in one unbroken sweep from the Cove round to the Windmills, so a new player has nearly a third of the basin to learn in.

---

## 3. Three risk rings

The rings are not circles. Ring 1 is pulled out to the east and south like candlelight in a draught, so a nervous wizard still gets a long walk. North and west turn dangerous fast.

| Ring | Name | Area | Lands | What it feels like |
|:---:|---|---:|---|---|
| 1 | **Hearthlight** | 0.74 km² | 1, 4, 5, 9, 11, 14 | Lanterns lit, scavenger goblins, common and uncommon finds |
| 2 | **Duskwood** | 0.92 km² | 2, 3, 6, 7, 8, 12 | Lights thin out; thieves, skeletons, Wardens with opinions |
| 3 | **Farnight** | 0.90 km² | 10, 13, 15, 16 | No lanterns but your own; elites, heavy fractures, the best relics |

Every land lies at least 98% inside its own ring. Exact edges are `RING_1` and `RING_2` in the script, as distance from Sanctuary by compass bearing.

**ASCII fractures follow the rings:** barely there in Hearthlight, seams and inscriptions in Duskwood, open wounds in Farnight. The locked rule of at least 85% solid painted surface still holds in the Rift.

---

## 4. Six Extraction Waystones

| | Waystone | Place `(x, z)` | Height | Ring | Serves | Catch |
|---|---|---|---:|:---:|---|---|
| W1 | **Cove** *(canon)* | `(-200, 172)` | 2 | 1 | Sanctuary, Cove, Root-Hollow, Ruins | The easy one, so thieves wait near it |
| W2 | **Moor** *(canon)* | `(-160, -462)` | 56 | 2 | Moor, Bastion, Briarwood, Mines | On open heath, seen from all round |
| W3 | **Breakwater** | `(215, 662)` | -7 | 1 | Harbor, Herbalist Valley | One way in, along the water |
| W4 | **Threshing-Floor** | `(715, -70)` | 50 | 1 | Windmills, Fen | The mills hide what comes up behind |
| W5 | **Unwritten Ford** | `(-625, 350)` | 18 | 3 | Badlands, Crypts | In the open on the edge of the dead riverbed |
| W6 | **Snowline** | `(340, -640)` | 98 | 3 | Observatory, Rift | Exposed saddle; two roads meet there |

Walk by road from each hub to its nearest Waystone:

| Land | Nearest | Metres | Walk | | Land | Nearest | Metres | Walk |
|---|:---:|---:|---:|---|---|:---:|---:|---:|
| 1 Sanctuary | W1 | 293 | 1:32 | | 9 Windmills | W4 | 137 | 0:43 |
| 2 Bastion | W2 | 472 | 2:28 | | 10 Mines | W2 | 576 | 3:00 |
| 3 Root-Hollow | W1 | 302 | 1:34 | | 11 Harbor | W3 | 139 | 0:43 |
| 4 Cove | W1 | 74 | 0:23 | | 12 Observatory | W6 | 240 | 1:15 |
| 5 Fen | W4 | 491 | 2:33 | | 13 Crypts | W5 | 283 | 1:28 |
| 6 Moor | W2 | 81 | 0:25 | | 14 Herbalist | W3 | 573 | 2:59 |
| 7 Briarwood | W2 | 472 | 2:27 | | 15 Badlands | W5 | 245 | 1:17 |
| 8 Ruins | W1 | 200 | 1:03 | | 16 Rift | W6 | 277 | 1:27 |

No hub is more than three minutes' walk from a way out. The Mines are the farthest: the best crystals have the longest carry home.

---

## 5. Waters

| Water | Course | Length | Level (m) |
|---|---|---:|---|
| **Moonwater** | Mirror Tarn `(0, -612)`, past the Moor, Falls Tarn `(-12, -190)`, cascade, the fork at `(-10, -10)` | 629 m | 108 to -1.6 |
| **South River** | The fork, past the Cove and Ruins, into Lantern Water beside the Harbor | 785 m | -1.6 to -12 |
| **East River** | The fork, under Moonlit Bridge, gone at the Swallow `(222, -18)` below the citadel's mountain | 254 m | -1.6 to -3 |
| **Fen Brook** | Mothwater Pond `(508, 512)`, north through the Fen to the East River | 656 m | 15 to -2.7 |
| **Briar Beck** | Mine hills `(-480, -400)`, Briarwood, into the Cove Pool `(-78, 170)` | 763 m | 44 to -3 |
| **Miller's Race** | Mountain spring `(400, -170)`, below the mill hill, into the Fen Brook | 460 m | 58 to -0.4 |
| **The Unwritten River** *(dry)* | Badlands `(-770, -40)`, Unwritten Ford, Crypts, to the shore of Lantern Water | about 1 km | dry |

Lantern Water lies at -12 m along the south edge, about 720 m wide at its broadest. Every river falls all the way down, and all but the East River end in other water.

### Fourteen crossings

| Crossing | Place | Over | Joins |
|---|---|---|---|
| **Moonlit Bridge** *(canon)* | `(92, 17)` | East River | Sanctuary, Bastion |
| **West Causeway** *(canon)* | `(-1, 111)` | South River | Sanctuary, Cove |
| **Ruin Causeway** *(canon)* | `(-7, 314)` | South River | Sanctuary, Ruins |
| **Cascade Crossing** *(canon)* | `(-8, -90)` | Moonwater | Root-Hollow, Bastion |
| **Fen Footbridge** *(canon)* | `(292, 129)` | Fen Brook | Sanctuary, Fen |
| **Hidden Boards** *(canon name, new place)* | `(-169, 135)` | Briar Beck | Cove, W1 |
| **Postern Span** | `(5, -306)` | Moonwater | Bastion ridge tunnel, Moor |
| **Starfall Bridge** | `(-8, -534)` | Moonwater | Moor, Observatory |
| **Toll-Root Bridge** | `(-280, -117)` | Briar Beck | Root-Hollow, Briarwood |
| **Thornwater Log** | `(-345, -205)` | Briar Beck | Moor, Briarwood |
| **Sluice Boards** | `(314, 102)` | Miller's Race | Bastion east tunnel, Fen |
| **Springhead Stones** | `(461, 481)` | Fen Brook | Harbor, Herbalist Valley |
| **Ferryman's Bridge** | `(20, 588)` | South River | Ruins, Harbor |
| **Eel-Weir Boards** | `(24, 616)` | South River | Crypts, Harbor |

---

## 6. Roads and underways

| Kind | Count | Total | Character |
|---|---:|---:|---|
| **Lantern roads** | 12 | 3.8 km | Cobbled, a lamp every 50 m. They join every Hearthlight land, plus the Bastion, Root-Hollow and Briarwood |
| **Footpaths** | 27 | 9.0 km | Worn earth, stiles, cairns. They reach everything else |
| **Hidden trails** | 2 | 1.4 km | The goblins' high trail (Mines to Observatory) and the west ledge (Badlands to Mines). Found, never signposted |
| **Citadel halls** | 2 | 0.1 km | Gate to ridge mouth `(105, -165)` and east mouth `(161, -97)`, inside the castle |

Half the road length climbs less than 6 in 100. The steepest stretch is 38 in 100, well under the walkable limit of 90.

- **Outer loop.** Harbor, Herbalist Valley, Windmills, W4, Firebreak Lodge, Rift, W6, Observatory, Moor, Mines, Briarwood, Badlands, W5, Crypts and back to the Harbor. No land is a dead end.
- **Wayside hearths.** Any road longer than 300 m gets one lit resting place near its middle. **Firebreak Lodge** `(440, -330)` and the **Lunar Arch** `(-400, 240)` are the two big ones, each at a junction.

**Three underways** (dashed cyan on the map; lengths are map distance, not a built tunnel):

| Underway | From, to | Length | Use |
|---|---|---:|---|
| **Catacomb Trail** | Ruins, Crypts | 386 m | A dark way into tier 3 that skips the open valley |
| **Goblin Underway** | Mines, Briarwood | 403 m | Where thieves run with your things; follow them |
| **The Undertow** | The Swallow, the Rift's floor | 690 m | One way only. The East River carries you under the mountain. A shortcut to the Rift with no way back |

---

## 7. Beacons and earned views

| Beacon | Place | Top (m) | Seen from road spots |
|---|---|---:|---:|
| **Crown Watch**, a spire on the summit above the citadel | `(272, -298)` | 229 | 94% |
| **Lunar Arch** | `(-400, 224)` | 77 | 83% |
| **Harbor Light** | `(160, 676)` | 35 | 59% |
| **Observatory Dome** | `(110, -694)` | 156 | 51% |
| **Windmill Ridge** | `(640, 8)` | 70 | 42% |
| **Sector-Zero Monolith** | `(622, -612)` | 143 | 25% |

At least one beacon is in line of sight from 99% of road spots, and two or more from 97%. That is over bare ground; trees will hide some, so leave a gap in the canopy toward a beacon in every road pocket.

The Monolith is seen least on purpose. Its first full view should be a shock at Firebreak Lodge or the Snowline. Bare ground also shows its top from the Windmills, so plant a screen of trees there or let it be a far-off glint.

| Earned view | Climb | What it shows |
|---|---|---|
| Crown Watch `(272, -298)` | Up the citadel's mountain | The whole basin |
| Bastion ridge mouth `(105, -165)` | Out of the library's postern | The Moor and Moonwater, after all those ceilings |
| Observatory `(110, -670)` | 76 m up from the Moor | South along the river to the Harbor lights |
| Windmill Ridge `(640, 8)` | Up the terraces | Lit fen, and the dark mountain behind it |
| Lunar Arch `(-400, 240)` | Out of the Briarwood | Badlands on one side, home on the other |
| Harbor Light `(160, 676)` | Stairs | Back north to the citadel over the water |

---

## 8. How long it takes

From the code: walk 3.2 m/s, sprint 5.8 m/s (`cozy_player.gd`); 100 stamina, 24/s spent sprinting, 13/s regained walking after 0.45 s (`cozy_vitals.gd`). A full sprint lasts 4.2 s. Sprinting whenever there is breath works out at **4.08 m/s**; that is the honest "sprint" column. Pure sprint is only a floor for stamina-buffed wizards.

| Crossing | Metres | Walk | Sprint and recover | Pure sprint |
|---|---:|---:|---:|---:|
| Edge to edge, straight | 1,600 | 8:20 | 6:32 | 4:36 |
| Corner to corner, straight | 2,263 | 11:47 | 9:15 | 6:30 |
| Badlands to Windmills, by road | 1,600 | 8:20 | 6:32 | 4:36 |
| Observatory to Harbor, by road | 1,720 | 8:58 | 7:02 | 4:57 |
| Mines to Herbalist Valley, by road | 1,620 | 8:26 | 6:37 | 4:39 |
| Crypts to Rift, by road | 1,692 | 8:49 | 6:55 | 4:52 |
| Crypts to Observatory, by road (the farthest pair) | 1,793 | 9:20 | 7:19 | 5:09 |

**From Sanctuary, by road:**

| To | Metres | Walk | Sprint and recover | | To | Metres | Walk | Sprint and recover |
|---|---:|---:|---:|---|---|---:|---:|---:|
| Bastion gate | 203 | 1:04 | 0:50 | | Herbalist Valley | 673 | 3:30 | 2:45 |
| Cove | 219 | 1:09 | 0:54 | | Briarwood | 726 | 3:47 | 2:58 |
| Fen | 281 | 1:28 | 1:09 | | Crypts | 777 | 4:03 | 3:10 |
| Ruins | 385 | 2:00 | 1:34 | | Rift | 915 | 4:46 | 3:44 |
| Root-Hollow | 447 | 2:20 | 1:50 | | Badlands | 965 | 5:01 | 3:56 |
| Harbor | 587 | 3:03 | 2:24 | | Mines | 1,089 | 5:40 | 4:27 |
| Moor | 595 | 3:06 | 2:26 | | Observatory | 1,133 | 5:54 | 4:38 |
| Windmills | 635 | 3:18 | 2:36 | | | | | |

Times are flat-speed travel only, with no stops, fights or load penalty. **Three sample trips:** a gentle evening (Sanctuary, Fen, Windmills, W4) is 772 m, 4 minutes on foot. A crystal run (Sanctuary, Mines, W2) is 1,665 m, just under 9 minutes. A Rift raid (Sanctuary, Rift, W6) is 1,192 m, a little over 6. Add looting and trouble to all three.

---

## 9. Original geography

The deprecated `game/province/` prototype records which Bright Sands place sat where. This layout keeps only the dimensions, and differs from that record at each main point:

| Recorded there | Here |
|---|---|
| River runs north-west to south-east | River runs north to south, forks, and one arm goes underground |
| Citadel on a central island | Citadel in a mountain north-east of the centre; the centre is the safe hearth |
| Deadliest zone and wreck in the north-west | Deadliest zone in the north-east, behind the citadel |
| North-east is low to mid risk | North-east is tier 3 |
| Swamp in the south-west | Dry mesas and crypts to the west and south-west; the only wetland is east |
| Lagoon in the south-east | Lake in the middle of the south; the south-east is a herb valley |

This compares against the repo's own notes, not the original game's map.

---

## 10. For whoever builds it

- **Streaming.** 64 m cells give a 25 x 25 grid (625 cells). The canon 4 x 4 active window is then 256 m across, about three to four pockets. The six beacons and the lit windows of each land must exist in the distant LOD.
- **World edge.** Mountains north, mesas west, downs east, water south. Continue the land past 800 m in low detail; never show a rim or a void.
- **Build order.** (1) Sanctuary, Bastion, Cove, Root-Hollow at the new spacing, to prove the pockets work. (2) Fen, Windmills, Valley, Harbor: finishes Ring 1. (3) Moor, Briarwood, Ruins, Observatory. (4) Mines, Crypts, Badlands, Rift.
- **Beware the existing slice.** The spec calls it 88 m x 88 m, but the ground grid in `cozy_layout.gd` is now 126 m x 130 m. Its coordinates do not scale to these by one factor; move each set piece to its new hub.

**New assets this layout asks for:** Crown Watch spire, Lunar Arch, a 90 m Monolith, windmill, observatory dome, harbor houses and lighthouse, disk-mesa rock kit, crypt vault kit, mine adit kit.

**Open questions for the lead:**
1. Does Sanctuary stay inside the raid map at this size, or become the lobby you leave from?
2. Is a second start point wanted for co-op? Every trip now begins in the middle.
3. Should load slow the wizard? Today weight only limits what fits in the satchel, and a penalty would change every time above.

### Checks

```
python game/cozy_lab/tools/render_1600m_map.py            # check the layout, draw the map
python game/cozy_lab/tools/render_1600m_map.py --report   # check the layout, print every number used here
```

The script fails if lands overlap or leave the map, a land strays from its ring, a canon bearing drifts, a river runs uphill or stops short, a road enters water without a named bridge, or a road is too steep. All of these pass.
