# 05: Enemy Bestiary, Boss Encounters & AI Combat Bible

> **Status:** Draft 1, 2026-12-30. Design only: no game code was changed.
> **Covers:** 35 creatures in four factions, 6 of them boss or mini-boss fights, with combat numbers, telegraphs, spell counterplay, drops, spawning and AI rules.
> **Built on:** the live scripts in `game/cozy_lab/scripts/`, the 16 regions and threat rings in `render_1600m_map.py`, the models in `models_v4_pack/`, and Volumes 01 to 04.

**Contents:** [1. Fairness rules](#1-fairness-rules-for-a-free-camera) · [2. The whole bestiary](#2-the-whole-bestiary-at-a-glance) · [3. Sector-Zero](#3-sector-zero--the-hewn) · [4. Goblin Court](#4-the-goblin-hollow-court) · [5. Bastion & Moonfall](#5-oracle-bastion--moonfall-undead) · [6. Wilds & Caverns](#6-wilderness--cavern-guardians) · [7. Who lives where](#7-who-lives-where) · [8. AI rules](#8-ai-rules) · [9. Loot & trophies](#9-loot--trophies) · [10. Godot data](#10-godot-data-and-rules) · [11. Build notes](#11-build-notes)

---

## 1. Fairness rules for a free camera

`C` and `P` are never locked. A player may meet any creature here from above, over the shoulder or through the wizard's eyes, and may switch in the middle of a swing. So **no attack may depend on the camera, and no warning may depend on seeing it.**

What each view can see at 16:9, from `cozy_camera_rig.gd`:

| View | Sees | Cannot see |
|---|---|---|
| 2.5D, Close zoom | about 6.7 m to each side, 7.5 m up and down the screen | Anything hidden by a roof or canopy |
| 2.5D, Cozy zoom | about 10 m and 11.5 m | The same |
| Over the shoulder | a 94° cone, 79° while aiming | Everything behind |
| First person | a 109° cone from 0.95 m up | Everything behind. Flat rings on the ground are nearly edge-on |

### The ten rules

1. **One clock.** *Telegraph* means the time from the first warning to the moment it can hurt. For shots it is the time to release, and the flight comes on top. All shipped numbers in this document are converted to this clock.
2. **You can always walk out.** Areas, lanes and room attacks are warned for at least `0.35 s + distance to safety / 3.2 m/s`. That is a reaction plus an ordinary walk: no sprint, no spell, no stamina.
3. **Floors.** Melee 0.60 s. Shots 0.75 s and never faster than 7 m/s. Lanes and areas 0.70 s. Grabs 1.00 s. Room attacks 2.00 s.
4. **Behind you costs extra.** If the attacker is more than 40° off the way the wizard faces when it begins, add **0.30 s**. This reads `player.facing`, never the camera, so all three views get the same fight and turning the camera gains nothing.
5. **Three channels.** Every windup has a pose, a spatial sound and a HUD edge marker pointing at its source. Any one of them must be enough. Color is never the only difference: lanes use chevrons, areas a filling ring, grabs a hand, room attacks a double ring.
6. **Stand the warning up.** Ground markers get a curtain of marks at least 1.2 m high so that first person can read them. Anything that falls gets a full-size shadow so that 2.5D can.
7. **Aim locks.** Areas, lanes and rooms lock their aim when the windup begins. Melee may turn until 0.15 s before the hit. Nothing follows a Phase Blink.
8. **Take turns.** At most **two** creatures may be winding up at once, and only one of them with an area, lane or room attack. Co-op allows one more per extra wizard.
9. **Aegis always works.** `take_damage()` swallows any blow while the ward is up, and no creature is allowed to pierce it. Grabs and thefts are not blows.
10. **Hands off the player.** No creature turns, shakes, blinds or locks the camera, inverts controls, or fully roots the wizard. Slows never stack, and no area or lane attack may begin while a slow is running.

**Reach is mutual.** A player's bolts stop at 8.5 m, so nothing may begin an attack from more than 8 m away. Bosses are exempt inside their own arenas.

### What a spell is worth

| | Mana | Cooldown | In a fight |
|---|:---:|:---:|---|
| **Arcane Bolt** | 12 | 0.35 s | 1 damage at 8.5 m/s |
| **Aether Surge** | 24 | 0.65 s | 2 damage at 12.5 m/s. Breaks plates and pots |
| **Arcane Aegis** | 20 | 5.5 s | Stops everything for 3 s |
| **Phase Blink** | 16 | 3 s | 4.5 m, stopped by walls and ledges |
| **Aether Snare** | 18 | 4 s | 2.6 m circle, up to 12 m away, 3.5 s |
| **Starlight Nova** | 28 | 5 s | 1 damage to all within 4.5 m, throws them 3.2 m, reveals, **breaks windups** |
| *Staff thrust* | 0 | 0.52 s | 1 damage at 2.25 m for 10 stamina. Also breaks Light windups |

Both bolts cost **12 mana per point of damage**, and mana hardly returns by itself. A full bar is therefore worth 8 HP of enemy. Every HP number below was set against that, and every boss arena holds enough crystal to finish the fight.

**Poise** says what breaks a windup. **Light:** Nova or staff thrust. **Heavy:** Nova only, and it is pushed half as far. **Anchored:** nothing, and it is never pushed. **Exposed**, wherever it appears, means double damage. As in the shipped game, a bolt hurts but does not interrupt, and a snare slows the feet but does not stop a swing.

---

## 2. The whole bestiary at a glance

| # | Creature | Ring | HP | Roused speed | Shortest telegraph | Top damage | Best answer |
|---|---|:---:|:---:|:---:|:---:|:---:|---|
| 3.1 | Bad-Sector Automaton | 3 | 6 | 2.2 | 1.00 s | 22 | Phase Blink |
| 3.2 | Bit-Leech Crawler | 2, 3 | 1 | 3.6 | 1.00 s | – | Starlight Nova |
| 3.3 | Cipher Shade | 2, 3 | 3 | 2.8 | 0.70 s | 14 | Starlight Nova |
| 3.4 | Syntax Gargoyle | 3 | 4 | 3.4 | 1.40 s | 24 | Phase Blink |
| 3.5 | Checksum Pillar Mimic | 2, 3 | 5 | – | 0.75 s | 26 | Starlight Nova |
| 3.6 | Hex Hound | 3 | 2 | 5.0 | 0.80 s | 16 | Aether Snare |
| 3.7 | Glitch Wraith | 3 | 4 | 2.6 | 1.00 s | 20 | Keep walking |
| 3.8 | **Hacker Man, Sector-Zero Avatar** | 3 | 6 | 2.6 | 0.90 s | 36 | Interrupt him |
| 4.1 | Goblin Scavenger | 1, 2 | 1 | 3.2 | – | – | Let it be |
| 4.2 | Goblin Thief | 1, 2 | 1 | 4.0 | 1.00 s | – | Aether Snare |
| 4.3 | Aggressive Goblin (Raider) | 2 | 2 | 3.9 | 0.60 s | 14 | Aether Surge |
| 4.4 | Goblin Tinkerer | 2, 3 | 2 | 3.0 | 0.90 s | 8 | Arcane Bolt |
| 4.5 | Goblin Root-Shaman | 2 | 3 | 2.4 | 1.30 s | 10 | Aether Surge |
| 4.6 | Goblin Alchemist Bomber | 2, 3 | 2 | 2.8 | 1.30 s | 18 | Aether Surge |
| 4.7 | Goblin Scrap-Brute | 2, 3 | 6 | 2.4 | 1.00 s | 26 | Phase Blink |
| 4.8 | Goblin Snare-Trapper | 1, 2 | 2 | 3.0 | 0.70 s | 12 | Arcane Bolt |
| 4.9 | Goblin Briar-Rat Rider | 2, 3 | 3 | 5.2 | 0.95 s | 18 | Aether Snare |
| 4.10 | **King Rattlebag** | 2 | 14 | 3.2 | 0.80 s | 22 | Starlight Nova |
| 4.11 | **King Rattlebag's Floppy-Scrap Walker** | 3 | 36 | 2.4 | 0.90 s | 36 | Snare, then Surge |
| 5.1 | Oracle Warden | 2 | 3 | 2.6 | 0.61 s | 22 | Aether Snare, then leave |
| 5.2 | Vault Inquisitor | 2 | 5 | 2.8 | 0.80 s | 24 | Aether Snare, then leave |
| 5.3 | Grand Library Tome-Golem | 2 | 7 | 2.0 | 0.95 s | 24 | Return the book |
| 5.4 | Skeleton Sentinel | 2, 3 | 2 | 2.3 | 0.60 s | 18 | Aether Surge |
| 5.5 | Voidglass Hollow Knight | 3 | 8 | 2.6 | 0.95 s | 30 | Arcane Aegis |
| 5.6 | Biting Grimoire Mimic | 2, 3 | 2 | 3.2 | 0.75 s | 14 | Starlight Nova |
| 5.7 | Moonfall Crypt-Lich | 3 | 9 | 1.8 | 0.90 s | 22 | Arcane Bolt the lantern |
| 5.8 | **Astral Archon Sentinel** | 3 | 40 | 2.4 | 0.95 s | 40 | Starlight Nova |
| 6.1 | Briarwood Root-Walker | 2 | 6 | 1.8 | 1.10 s | 20 | Starlight Nova |
| 6.2 | Fen Lantern-Stalker | 1, 2 | 3 | 3.0 | 0.90 s | 18 | Arcane Bolt the lamp |
| 6.3 | Ancient Moss Golem | 1, 2 | 8 | 1.7 | 1.10 s | 20 | Leave it alone |
| 6.4 | Arcane Mimic Chest | 1, 2, 3 | 4 | 3.2 | 0.80 s | 18 | Read the prompt |
| 6.5 | Fen Slime King | 1 | 10 | 2.0 | 0.90 s | 20 | Starlight Nova |
| 6.6 | Cavern Amethyst Basilisk | 3 | 7 | 2.8 | 0.75 s | 24 | Arcane Aegis |
| 6.7 | **Amethyst Basin Wyrm** | 3 | 44 | 3.0 | 1.15 s | 38 | Siphon it |
| 6.8 | **Elder Fen Bog-Titan** | 3 | 40 | 1.6 | 0.95 s | 30 | Starlight Nova |

*HP is for one wizard. Bosses scale by 1.6 for two and 2.2 for three. Telegraphs and damage never scale. The Avatar's 6 are marks, not health.*

---

## 3. Sector-Zero & the Hewn

What is left when something is cut out of the world. None of it is wicked. It is all still trying to do what it was for. **Shared language:** every one of them *flares* cyan on the part about to strike, a beat before the windup. Copies of the Hacker Man never do.

### 3.1 Bad-Sector Automaton

`bad_sector_automaton` · folk name *the Sour Warden* · model `enemy_sector_warden_v4`

> A Warden was hewn out of the world and only the patrol was left behind. Something put armour on the patrol.

| Habitat | Ring | HP | Speed, calm / roused (m/s) | Notices at | Poise | When snared |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Floppy Badlands, Sector-Zero Rift | 3 | 6 | 1.0 / 2.2 | 12 m | Heavy | 0.8 m/s |

| Attack | Kind | Telegraph | Damage | Shape |
|---|---|:---:|:---:|---|
| Stuck Halberd | area | **1.10 s** | 22 | 2.2 m circle in front of it, repeated on the same spot |
| Shoulder-Through | lane | **1.00 s** | 20 | 6 m rush, 2.2 m wide |

**Behaviour.** It reads the ground the way a worn needle reads a page. If the Stuck Halberd misses, it swings again **at the same spot**, up to three times, before it looks up. Step beside the first swing and the next two are free time. A lit plate on its back takes double damage.

**Tell.** Pauldron plates slide open and flare, then the halberd rises. Two low clicks, one per retry.

| Spell | What it does here |
|---|---|
| Arcane Bolt | 1 to the front, 2 to the back plate. |
| Aether Surge | 2 to the front, 4 to the back plate. The best use of 24 mana here. |
| Arcane Aegis | Absorbs one swing. Time it for the first, then walk round during the retries. |
| Phase Blink | Blink **through** it: 4.5 m clears its body and lands you behind the plate. |
| Aether Snare | Slows its turn as well as its walk, so the back stays open for the full 3.5 s. |
| Starlight Nova | Breaks the windup and ends the retry loop early. Save it for when two are awake. |

**Drops.** Aetherite Fragment 35% · Unreadable Shard 12% · **Sour Pauldron** (`trophy_sour_pauldron`, epic) 25%

### 3.2 Bit-Leech Crawler

`bit_leech_crawler` · folk name *a sipper* · model `enemy_bit_crawler_v4`

> Folk say it was a tick that drank from a seam. It has been thirsty for exact amounts ever since.

| Habitat | Ring | HP | Speed, calm / roused (m/s) | Notices at | Poise | When snared |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Moonfall Ruins, Floppy Badlands, Sector-Zero Rift, Crystal Cavern Mines | 2–3 | 1 | 1.4 / 3.6 | 9 m | Light | 0.5 m/s |

| Attack | Kind | Telegraph | Damage | Shape |
|---|---|:---:|:---:|---|
| Latch | grab | **1.00 s** | – | leaps 2.5 m and clings. Drains 6 mana a second for 4 s, never below 12 |

**Behaviour.** Hunts in threes and goes for whoever is siphoning. It hurts nothing but the mana bar, and it can never drain the last 12, so one Arcane Bolt is always left. Pop it and every point it drank drops as a mote you can walk over.

**Tell.** Rears on its back legs, front claws spread, with a rising sip. A clinging one shows as a HUD tag, since first person cannot see its own back.

| Spell | What it does here |
|---|---|
| Arcane Bolt | One bolt, one leech. |
| Aether Surge | Wasted: twice the mana for the same one leech. It does not pierce. |
| Arcane Aegis | A latch on the ward slides off and leaves the leech on its back for 1.5 s. |
| Phase Blink | Shakes off every leech that is clinging. |
| Aether Snare | Holds the pack in one 2.6 m circle, ready for the Nova. |
| Starlight Nova | Kills the whole pack, clinging or not, and returns the mana. 28 mana for three leeches usually pays for itself. |

**Drops.** Miststone Fragment 25% · Mana Phial 5% · **Sipper's Belly** (`trophy_sipper_flask`, common) 10%

### 3.3 Cipher Shade

`cipher_shade` · folk name *the Unread* · model `enemy_cipher_shade_v4`

> A letter nobody opened, walking about in its envelope. It would like very much to be read, and has forgotten how one asks.

| Habitat | Ring | HP | Speed, calm / roused (m/s) | Notices at | Poise | When snared |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Moonfall Ruins, Sector-Zero Rift | 2–3 | 3 | 1.4 / 2.8 | 11 m | Light | 0.4 m/s |

| Attack | Kind | Telegraph | Damage | Shape |
|---|---|:---:|:---:|---|
| Sealed Verse | shot | **0.85 s** | 14 | one ribbon bolt, 8 m range. Flies at 6 m/s |
| Sash Snap | melee | **0.70 s** | 12 | 1.6 m reach if crowded |

**Behaviour.** While its sash is wound tight it is **sealed** and spells slide off with a dull chime. It unseals to attack, from the start of the windup until 1.2 s after the shot. Fight it by answering, not by opening. Its shadow disc is always visible, sealed or not.

**Tell.** The sash unwinds and its writing lights from hem to hood. Paper rustle, then a held breath.

| Spell | What it does here |
|---|---|
| Arcane Bolt | Start as the sash unwinds. Three bolts fit inside one opening, which is exactly enough. |
| Aether Surge | Two in one opening finish it, but you have to begin on time. |
| Arcane Aegis | Swallows the verse. The ward gives you the opening for free. |
| Phase Blink | Closes to staff range just after a shot, while it is still open. |
| Aether Snare | Holds it in reach. It does not unseal it. |
| Starlight Nova | **Reads it aloud:** strips the seal for 4 s, on top of the damage. |

**Drops.** Ash Scroll 30% · Lapis Scroll 8% · **Unread Ribbon** (`trophy_unread_ribbon`, uncommon) 10%

### 3.4 Syntax Gargoyle

`syntax_gargoyle` · folk name *the Bracket Twins* · model `enemy_syntax_gargoyle_v4`

> The masons always carved them in pairs, one to begin a thing and one to end it. No one remembers what goes between.

| Habitat | Ring | HP | Speed, calm / roused (m/s) | Notices at | Poise | When snared |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Sunken Crypts, Sector-Zero Rift | 3 | 4 | 0.0 / 3.4 | 14 m | Heavy | 1.2 m/s |

| Attack | Kind | Telegraph | Damage | Shape |
|---|---|:---:|:---:|---|
| Closing Dive | area | **1.40 s** | 24 | 2.4 m shadow circle, locked when the climb ends |

**Behaviour.** Always two, on facing plinths, and they wake only when somebody walks **between** them. They dive in turn, never together, and a landed gargoyle is stuck in the paving for 1.6 s. Drop one and the other freezes for 4 s, looking for its partner.

**Tell.** Wings crack open, then a shadow ring draws itself on the ground at full size. The ring and a falling whistle carry the warning even if the roof hides the dive.

| Spell | What it does here |
|---|---|
| Arcane Bolt | Good on the grounded one. It is out of the 8.5 m range at the top of the climb. |
| Aether Surge | Two of them during one landing is a kill. |
| Arcane Aegis | Holds against a dive and leaves the gargoyle stuck for the usual 1.6 s. |
| Phase Blink | Leaves the ring in one step, and also carries you out from between the plinths. |
| Aether Snare | Useless in the air. On a stuck one, adds 1 s to the 1.6. |
| Starlight Nova | Breaks the climb if cast before it leaves the plinth. Costs it the dive. |

**Drops.** Voidglass Fragment 15% · Pilgrim Bell 20% · **The Left Bracket** (`trophy_left_bracket`, epic) 25%

### 3.5 Checksum Pillar Mimic

`checksum_pillar_mimic` · folk name *the Extra Pillar* · model `enemy_checksum_mimic_v4`

> Every ruined aisle was built with an even number of pillars. If you count an odd one, count again from further away.

| Habitat | Ring | HP | Speed, calm / roused (m/s) | Notices at | Poise | When snared |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Moonfall Ruins, Sunken Crypts, Floppy Badlands | 2–3 | 5 | does not move | 3.5 m | Anchored | unaffected |

| Attack | Kind | Telegraph | Damage | Shape |
|---|---|:---:|:---:|---|
| Falling Total | lane | **1.20 s** | 26 | topples 4 m along its own facing, 2.4 m wide |
| Bite Down | melee | **0.75 s** | 16 | 2 m reach, only while the jaws are open |

**Behaviour.** It stands in a row of real pillars and never moves off its plinth. After a topple it takes 2.5 s to stack itself up again, jaws open, taking double damage. Closed, it takes 1 from anything.

**Tell.** **Before the fight:** its two halves do not quite meet, its runes count down while the others stand still, and moss never grows on it. **In the fight:** stone grinds, the lane fills with chevrons.

| Spell | What it does here |
|---|---|
| Arcane Bolt | Costs 12 mana to ask whether a pillar is a pillar. A real one does not flinch. |
| Aether Surge | 4 damage into an open jaw. |
| Arcane Aegis | Stops the topple outright. |
| Phase Blink | 4.5 m clears the lane from any point in it. |
| Aether Snare | Nothing. It is already standing still. |
| Starlight Nova | Reveals it from 4.5 m without waking it. The polite way to check an aisle. |

**Drops.** Aetherite Fragment 30% · Cobalt Mirror 8% · **Odd Capstone** (`trophy_odd_capstone`, rare) 10%

### 3.6 Hex Hound

`hex_hound` · folk name *the Six-Bark* · model `enemy_hex_hound_v4`

> It barks six times and stops. Shepherds say that if you ever hear a seventh, it has finished counting you.

| Habitat | Ring | HP | Speed, calm / roused (m/s) | Notices at | Poise | When snared |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Floppy Badlands, Sector-Zero Rift | 3 | 2 | 2.0 / 5.0 | 16 m | Light | 0.8 m/s |

| Attack | Kind | Telegraph | Damage | Shape |
|---|---|:---:|:---:|---|
| Sixth-Bark Pounce | lane | **0.80 s** | 16 | 5 m leap, 1.6 m wide |

**Behaviour.** Runs in pairs and circles at 5 m. It barks at a steady beat and pounces on the sixth, so the rhythm is the telegraph before the telegraph. At 5.0 m/s it is slower than a sprint (5.8), but your stamina lasts about four seconds and its does not run out.

**Tell.** Six evenly spaced barks. On the fifth it drops its chest to the ground, and the spine crystals light tail to head.

| Spell | What it does here |
|---|---|
| Arcane Bolt | Lead it. It runs in a circle, not at you. |
| Aether Surge | One hit, one hound. |
| Arcane Aegis | A pounce into the ward bowls it over for 1.2 s. |
| Phase Blink | Blink across the circle, not along it. |
| Aether Snare | **The answer.** At 15% speed the pack stops being a pack. |
| Starlight Nova | Throws both out of the ring and breaks a pounce. |

**Drops.** Moonbone Idol 4% · Miststone Fragment ×2 30% · **Sixth Collar** (`trophy_sixth_collar`, rare) 10%

### 3.7 Glitch Wraith

`glitch_wraith` · folk name *a Missing* · model `monster_glitch_wraith_v4`

> When a thing is forgotten but still missed, the missing takes a shape. It comes close because you smell of something loved, and it is trying to remember what.

| Habitat | Ring | HP | Speed, calm / roused (m/s) | Notices at | Poise | When snared |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Sunken Crypts, Sector-Zero Rift | 3 | 4 | 1.6 / 2.6 | 13 m | Light | 0.4 m/s |

| Attack | Kind | Telegraph | Damage | Shape |
|---|---|:---:|:---:|---|
| Echo Step | area | **1.00 s** | 20 | appears where you stood 2 s ago, 1.6 m circle |

**Behaviour.** It does not chase you. It chases **where you were**. An after-image marks the spot, then the wraith arrives in it. Keep walking and it is always late. Double back and you meet it. It will not cross a beat that a Skeleton Sentinel is still walking, and it gathers in any region where three or more crystals have been drained this raid.

**Tell.** Your own outline, drawn in pale squares, with the last ordinary sound you made played back a little too slowly.

| Spell | What it does here |
|---|---|
| Arcane Bolt | Drifts half aside from bolts at range. Reliable inside 4 m. |
| Aether Surge | Lands just after an Echo Step, when it is solid. |
| Arcane Aegis | Holds. Its touch costs warmth, not wards. |
| Phase Blink | Dangerous backwards. Blink forward, or sideways off your own trail. |
| Aether Snare | Pins it inside its own echo for a clean opening. |
| Starlight Nova | Scatters it: 1 damage, and it cannot echo for 5 s. |

**Drops.** Voidglass Fragment 20% · Blank Label 10% · **Phantom's Hem** (`trophy_phantom_hem`, epic) 25%

### 3.8 Hacker Man, Sector-Zero Avatar (BOSS)

`hacker_avatar` · folk name *Himself* · model `boss_hacker_avatar_v4`

> He wears it the way a lamplighter wears a ladder. The one inside is no taller than you, and he is looking for somebody.

| Habitat | Ring | HP | Speed, calm / roused (m/s) | Notices at | Poise | When snared |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Sector-Zero Rift | 3 | 6 marks | 0.0 / 2.6 | 40 m | Calls only | 1.4 m/s |

| Attack | Kind | Telegraph | Damage | Shape |
|---|---|:---:|:---:|---|
| Overwrite | area | **1.50 s** | 24 | a 3 m circle of floor is struck out for 6 s |
| Hew | lane | **1.10 s** | 28 | a cut across the arena, 2.8 m wide |
| Interrupt | shot | **0.90 s** | 16 | one square bolt. A hit also adds 2 s to the cooldown of your readied spell. Flies at 5.5 m/s |
| Turn the Page | room | **3.00 s** | 36 | half the floor goes blank. The kept half has the lit lantern |
| Escalate | area | **1.40 s** | – | phase 3 only. Everything he carries begins to fall |

**Lair.** World `(622, -612)`.

**Where.** The foot of the Sector-Zero Monolith, a 34 m court ringed by four ward pylons. **Mana.** 3 Miststones, which regrow at the start of each phase.

**The rule that makes this fight different.** He has no health. He has **6 marks**. Any damaging hit that lands *during one of his calls*, from the flare to the moment it goes off, breaks the call and takes one mark. An Arcane Bolt counts the same as an Aether Surge. A hit at any other time does nothing at all. Volume 1 asks for a fight won by interrupting and never by grinding, and this is that rule in code. The staff thrust counts too, so an empty mana bar never locks anyone out.

| Phase | Marks | What he does | What wins it |
|---|:---:|---|---|
| **1. The Hewer** | 6 → 3 | *Overwrite* and *Hew*, one at a time, then *Turn the Page* after every fourth call. He apologises to each piece of floor. | Read the flare, step out, and hit him before the call lands. **Phase Blink** crosses struck-out floor. **Starlight Nova** shows the next two pieces he will take. |
| **2. The Choir** | 3 → 0 | Splits into four. All of them cast *Interrupt*. Three are copies, and their bolts do 8. | **Copies never flare.** Find the one that does. **Aether Snare** pins the true one in place for its full 3.5 s, and copies pass straight through it. Hitting a copy only makes it hum. |
| **3. The Copyist** | none | He opens the cube. *Escalate* rains lamps, chairs, doors and half a bridge. **Nothing in this phase deals damage and nothing can be fought.** | Stand under three falling things with **Arcane Aegis** up, or catch them with `Hold F` for 1 s if you have no mana. Three kept ends it. Dropped ones are not a failure and another always falls. |

**The model.** `boss_hacker_avatar_v4` is 3.2 m tall, and Volume 1 says he never towers. Use it for phases 1 and 2 as a *thing he is wearing*. In phase 3 it comes apart into squares and `hacker_phantom_v4`, wizard-sized, is standing in it.

**Ending.** He is not killed. The arena goes quiet and hands over to Volume 1, scene 3.5. The chest of rewards appears after that scene, never during it.

| Spell | Use it for |
|---|---|
| Arcane Bolt | One mark if it lands mid-call, nothing otherwise. The cheapest tool for the job. |
| Aether Surge | Also one mark. Use it for the faster flight (12.5 m/s), not the damage. |
| Arcane Aegis | Blocks Interrupt and Hew. In phase 3 it *is* the win condition. |
| Phase Blink | Crosses struck-out floor, and leaves the bad half of a turned page. |
| Aether Snare | Holds the true caster in phase 2. Copies are not caught. |
| Starlight Nova | Shows the next two Overwrites. Scatters copies for 3 s. |

**Drops.** The Floppy Cipher 35% · Astral Heart 100% · The Little Black Tab 100% · **The Quiet Square** (`trophy_quiet_square`, legendary) 100%

---

## 4. The Goblin Hollow Court

Goblins do not die and do not hate you. A beaten goblin dives down the nearest hole, and what it drops is what it could not carry. Taken items always go to a burrow. **Shared language:** they are heard before they are seen, and every attack has a noise that goes *up* before it lands.

### 4.1 Goblin Scavenger

`goblin_scavenger` · folk name *the Pickings* · model `goblin_scavenger_v2` · **shipped** as `Scavenger`

> It can tell by the smell how long a boot has been alone. It was not looting that chest. It was keeping it company.

| Habitat | Ring | HP | Speed, calm / roused (m/s) | Notices at | Poise | When snared |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Waystone Cove, Emerald Fen, Herbalist Valley, Root-Hollow | 1–2 | 1 | 1.1 / 3.2 | 7.5 m | Light | 0.5 m/s |

**Behaviour.** Shipped behaviour, unchanged. It rummages, strolls, and runs from everyone at 7.5 m. It never attacks. A hit while it runs shakes its find loose. **Do not make it dangerous:** it is how a new player learns that not everything here wants a fight.

**Tell.** Nothing to warn about. Rummaging can be heard from 12 m, which makes it a free guide to unopened chests.

| Spell | What it does here |
|---|---|
| Arcane Bolt | Startles it into dropping what it carries. |
| Aether Surge | The same result for twice the mana. |
| Arcane Aegis | Not needed. |
| Phase Blink | Catches it at 3.2 m/s without a sprint. |
| Aether Snare | Holds it politely. It will talk. |
| Starlight Nova | Flushes it out of a burrow mouth. |

**Drops.** River Charm 20% · Duskberries ×2 35% · **Scavenger's Sack** (`trophy_scavenger_sack`, common) 10%

### 4.2 Goblin Thief

`goblin_thief` · folk name *the Soft Hands* · model `goblin_thief_v2` · **shipped** as `Thief`

> It trained for a year on a coat hung with eight bells. To its mind you are carrying a frightened thing, and it has come to help.

| Habitat | Ring | HP | Speed, calm / roused (m/s) | Notices at | Poise | When snared |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Emerald Fen, Root-Hollow, Briarwood Deep, Lantern Harbor | 1–2 | 1 | 2.6 / 4.0 | 13 m | Light | 0.6 m/s |

| Attack | Kind | Telegraph | Damage | Shape |
|---|---|:---:|:---:|---|
| The Tug | grab | **1.00 s** | – | 1.25 m reach. Takes the dearest thing in the main satchel |

**Behaviour.** Shipped behaviour, unchanged. It spirals round to your back, tugs for a full second, and runs at 4.0 m/s for up to 12 s. Catch it and it gives the item back without a grudge. Lose it and the item waits in its burrow. The Safe Pocket does not exist, as far as it can tell.

**Tell.** A giggle, the pack shaking, and the tug itself. **The HUD marker is specified but not yet shown:** `thief_tug` is raised in `cozy_creatures.gd` and nothing in `cozy_main.gd` draws it.

| Spell | What it does here |
|---|---|
| Arcane Bolt | One hit on a runner returns the item. |
| Aether Surge | Same, with a faster bolt: 12.5 m/s against its 4.0. |
| Arcane Aegis | Does nothing. A tug is not a blow. |
| Phase Blink | Breaks the tug (it lets go past 2.2 m) and wins the chase. |
| Aether Snare | **Best answer to a chase.** 4.0 m/s becomes 0.6. |
| Starlight Nova | Knocks the item loose from any runner within 4.5 m. |

**Drops.** Cobalt Mirror 5% · Pilgrim Bell 15% · **Thief's Glove** (`trophy_thief_glove`, uncommon) 10%

### 4.3 Aggressive Goblin (Raider)

`goblin_aggressive` · folk name *the Loud Cousins* · model `goblin_aggressive_v2` · **shipped** as `Raider`

> It agrees with the other goblins that a satchel should be opened. It has simply lost patience with asking.

| Habitat | Ring | HP | Speed, calm / roused (m/s) | Notices at | Poise | When snared |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Briarwood Deep, Moonfall Ruins, Root-Hollow | 2 | 2 | 0.0 / 3.9 | 11.5 m | Light | 0.6 m/s |

| Attack | Kind | Telegraph | Damage | Shape |
|---|---|:---:|:---:|---|
| Cleaver Rush | melee | **0.60 s** | 14 | 1.5 m reach with a short lunge |

**Behaviour.** Shipped pair hunter. One war cry (0.6 s) wakes its partner within 14 m, and they weave in from both sides. It notices a tired or wounded wizard from 14 m instead of 11.5. A beaten Raider dives down the nearest hole, insulted.

**Tell.** The war cry, then the cleaver arm goes up and back.

| Spell | What it does here |
|---|---|
| Arcane Bolt | Two bolts each. |
| Aether Surge | One each. Two Surges end the ambush for 48 mana. |
| Arcane Aegis | Raise it on the second cry. Both swings land inside 3 s. |
| Phase Blink | Blink past them, not away: they turn slowly after a lunge. |
| Aether Snare | Lay it on the line between them as they weave in. |
| Starlight Nova | Hits both, breaks both swings, and buys the space to run. |

**Drops.** Moss Tonic 20% · Verdant Fragment 15% · **Raider's War Horn** (`trophy_raider_horn`, uncommon) 10%

### 4.4 Goblin Tinkerer

`goblin_tinkerer` · folk name *the Clickers* · model `goblin_tinkerer_v4`

> About half of what it builds works. None of it works for the reason given.

| Habitat | Ring | HP | Speed, calm / roused (m/s) | Notices at | Poise | When snared |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Root-Hollow, Briarwood Deep, Floppy Badlands | 2–3 | 2 | 1.1 / 3.0 | 10 m | Light | 0.4 m/s |

| Attack | Kind | Telegraph | Damage | Shape |
|---|---|:---:|:---:|---|
| Rattle-Pot | shot | **0.90 s** | 8 | from a 1 HP pot that takes 2 s to set down and runs for 12 s. Flies at 6 m/s |

**Behaviour.** Runs to 6 m, sets down a kettle that spits rivets, and hides behind it. It also mends Scrap-Brutes and the Floppy-Scrap Walker for 1 HP every 3 s while it can touch them. Lay a relic with a shutter near it and it stops fighting to pray.

**Tell.** The pot shudders, its lid lifts, and it whistles up a scale. *Click* means it has fired.

| Spell | What it does here |
|---|---|
| Arcane Bolt | One for the pot. Do the pot first. |
| Aether Surge | Goes to the Tinkerer. The pot dies with its maker. |
| Arcane Aegis | Three seconds of rivets, absorbed. |
| Phase Blink | Gets behind the pot, which cannot turn. |
| Aether Snare | Holds it away from whatever it is mending. |
| Starlight Nova | Pops the pot and shoves the Tinkerer in one cast. |

**Drops.** Hub-Coin 10% · Miststone Fragment ×2 30% · **Nearly a Kettle** (`trophy_nearly_kettle`, uncommon) 10%

### 4.5 Goblin Root-Shaman

`goblin_root_shaman` · folk name *Old Hat* · model `enemy_goblin_shaman_v4`

> The hat is alive, and most of the clan believe it is the one giving the orders. The goblin under it has never denied this.

| Habitat | Ring | HP | Speed, calm / roused (m/s) | Notices at | Poise | When snared |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Root-Hollow, Briarwood Deep | 2 | 3 | 0.9 / 2.4 | 11 m | Light | 0.4 m/s |

| Attack | Kind | Telegraph | Damage | Shape |
|---|---|:---:|:---:|---|
| Root Ring | area | **1.30 s** | 10 | 2.6 m circle. A hit also slows your walk by half for 1.5 s |

**Behaviour.** Stays behind the others and ties a green thread to one of them, healing 1 HP every 3 s. The thread is bright and runs straight back to it. It never roots you completely, and while you are slowed no other goblin may begin an area or a lane attack.

**Tell.** The staff knocks twice. Spores rise in a knee-high curtain round the edge of the ring.

| Spell | What it does here |
|---|---|
| Arcane Bolt | Three, and it seldom moves. Cutting the thread needs only one hit on either end. |
| Aether Surge | First target, always. |
| Arcane Aegis | Blocks the damage **and** the slow. |
| Phase Blink | Out of the ring, or straight to the shaman. |
| Aether Snare | Roots do not hold a root-speaker: it shrugs this off in 1 s. |
| Starlight Nova | Breaks the ring and every thread within 4.5 m. |

**Drops.** Secluded Gloomroot 30% · Moonveil Mushroom 40% · **An Opinionated Hat** (`trophy_opinionated_hat`, rare) 10%

### 4.6 Goblin Alchemist Bomber

`goblin_alchemist_bomber` · folk name *No-Brows* · model `enemy_goblin_bomber_v4`

> It once had a laboratory, eyebrows and a brother-in-law. It speaks fondly of the laboratory.

| Habitat | Ring | HP | Speed, calm / roused (m/s) | Notices at | Poise | When snared |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Briarwood Deep, Floppy Badlands, Crystal Cavern Mines | 2–3 | 2 | 1.3 / 2.8 | 12 m | Light | 0.4 m/s |

| Attack | Kind | Telegraph | Damage | Shape |
|---|---|:---:|:---:|---|
| The Good One | area | **1.30 s** | 18 | lobbed flask, 4 to 8 m away, 2.4 m circle where it will land |

**Behaviour.** Keeps 4 to 8 m away and lobs. The flask can be shot out of the air. The keg on its back is the real target: a Surge there lights a 1 s fuse and the blast hits goblins for 2, wizards for 18.

**Tell.** A match strike, a delighted giggle, and a landing ring that fills like a clock.

| Spell | What it does here |
|---|---|
| Arcane Bolt | Pops the flask in flight, harmlessly. |
| Aether Surge | **Into the keg.** It solves the Bomber and its friends together. |
| Arcane Aegis | Swallows one blast. |
| Phase Blink | Inside 4 m it will not throw. Blink in. |
| Aether Snare | Keeps it inside its own blast circle. |
| Starlight Nova | Bats a flask in the air back the way it came. |

**Drops.** Mana Phial 25% · Greater Herbal Salve 10% · **The Last Eyebrow** (`trophy_last_eyebrow`, rare) 10%

### 4.7 Goblin Scrap-Brute

`goblin_scrap_brute` · folk name *Soup-Pot* · model `enemy_goblin_brute_v4`

> It ate the soup, wore the pot, and has been asked to guard things ever since. It would rather have more soup.

| Habitat | Ring | HP | Speed, calm / roused (m/s) | Notices at | Poise | When snared |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Briarwood Deep, Floppy Badlands | 2–3 | 6 | 1.0 / 2.4 | 11 m | Heavy | 0.8 m/s |

| Attack | Kind | Telegraph | Damage | Shape |
|---|---|:---:|:---:|---|
| Gatepost | area | **1.20 s** | 24 | club slam, 2.4 m circle in front |
| Barrel First | lane | **1.00 s** | 26 | 7 m charge, 2.4 m wide |

**Behaviour.** The barrel on its left shoulder and the pot on its head stop Arcane Bolts from the front. Two Surges knock the pot off for good. A charge that ends in a wall or tree stuns it for 2 s, so where you stand is half the fight.

**Tell.** It bangs the pot twice. For the charge it lowers the barrel and scrapes one foot.

| Spell | What it does here |
|---|---|
| Arcane Bolt | Clangs off the front. Full damage from behind. |
| Aether Surge | 2 through anything. The second one takes the pot. |
| Arcane Aegis | Stops the charge dead and stuns it for 1 s. |
| Phase Blink | Wait for the charge, blink sideways, let the wall do the work. |
| Aether Snare | Shortens a charge to about a metre. |
| Starlight Nova | Breaks the club slam. Does not move it far: pushes are halved. |

**Drops.** Deep Gloomroot Tonic 10% · Verdant Fragment ×2 35% · **Soup Helm** (`trophy_soup_helm`, rare) 25%

### 4.8 Goblin Snare-Trapper

`goblin_snare_trapper` · folk name *Patience* · model `enemy_goblin_trapper_v4`

> It hangs up something pretty and waits. It has caught nine wizards this way, and let every one of them go once it had tried on the hat.

| Habitat | Ring | HP | Speed, calm / roused (m/s) | Notices at | Poise | When snared |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Root-Hollow, Briarwood Deep, Herbalist Valley | 1–2 | 2 | 1.2 / 3.0 | 12 m | Light | 0.4 m/s |

| Attack | Kind | Telegraph | Damage | Shape |
|---|---|:---:|:---:|---|
| Jaw Trap | area | **0.75 s** | 6 | 0.9 m circle, from the click. A hit halves your walk for 1.5 s |
| Backhand Knife | melee | **0.70 s** | 12 | 1.4 m reach |

**Behaviour.** Lays up to three traps on paths, each under a dangling decoy, and circles behind while you look at it. Any trap can be sprung from a distance or disarmed with `Hold F`, and a sprung trap catches goblins too.

**Tell.** The decoy turns on its string and chimes once every 3 s. A trap clicks before it bites. The trap itself is waist-high iron and is never hidden under leaves.

| Spell | What it does here |
|---|---|
| Arcane Bolt | Springs a trap from range. |
| Aether Surge | Wasted on traps. One for the Trapper. |
| Arcane Aegis | A trap closes on the ward and breaks. |
| Phase Blink | Crosses a trapped path without touching it. |
| Aether Snare | Lay yours over its trap: the Trapper walks in to look. |
| Starlight Nova | Springs every trap in 4.5 m at once and reveals the Trapper. |

**Drops.** River Charm 25% · Trail Runner Elixir 10% · **Pretty Decoy** (`trophy_pretty_decoy`, uncommon) 10%

### 4.9 Goblin Briar-Rat Rider

`goblin_briar_rat_rider` · folk name *the Post* · model `enemy_goblin_rat_rider_v4`

> The rat is the professional. The goblin is there to hold the lantern and take the credit.

| Habitat | Ring | HP | Speed, calm / roused (m/s) | Notices at | Poise | When snared |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Briarwood Deep, Floppy Badlands | 2–3 | 3 | 2.4 / 5.2 | 14 m | Light | 0.8 m/s |

| Attack | Kind | Telegraph | Damage | Shape |
|---|---|:---:|:---:|---|
| Lantern Pass | lane | **0.95 s** | 18 | 8 m gallop, 1.8 m wide |

**Behaviour.** Rides straight through and past, then needs 2 s to turn. At 1 HP the rider falls off, becomes a Scavenger in every way that matters, and the rat goes home. If it sees you first it gallops to wake the nearest camp, and stopping it is a small chase of its own.

**Tell.** The lantern on its pole swings back, the rat squeals, and amber chevrons run down the lane.

| Spell | What it does here |
|---|---|
| Arcane Bolt | Easiest during the 2 s turn. |
| Aether Surge | 2 damage unseats the rider at once. |
| Arcane Aegis | The pass breaks on it, and the rat sits down for 1.5 s. |
| Phase Blink | Sideways, late. It cannot correct. |
| Aether Snare | **Lay it in the lane.** A snared gallop is a walk. |
| Starlight Nova | Unseats at 1 HP and breaks the run-up. |

**Drops.** Trail Runner Elixir 15% · Silverleaf Herb ×2 40% · **The Post's Lantern** (`trophy_post_lantern`, rare) 10%

### 4.10 King Rattlebag (MINI-BOSS)

`king_rattlebag` · folk name *Uncle of All Loose Things* · model `enemy_goblin_king_v4`

> He is not the largest goblin or the cleverest. He is the loudest, and he has never once turned away a lost spoon.

| Habitat | Ring | HP | Speed, calm / roused (m/s) | Notices at | Poise | When snared |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Briarwood Deep | 2 | 14 | 1.2 / 3.2 | 16 m | Heavy | 1.4 m/s |

| Attack | Kind | Telegraph | Damage | Shape |
|---|---|:---:|:---:|---|
| Royal Bash | melee | **0.80 s** | 20 | sceptre, 2 m reach |
| Sack Swing | area | **1.40 s** | 22 | 3 m circle all round him |
| Flung Treasure | shot | **0.90 s** | 12 | three finds in a fan. Flies at 6 m/s |
| Taxes | grab | **1.20 s** | – | 1.6 m reach. One item from the main satchel goes into the sack |

**Lair.** World `(-390, -150)`.

**Where.** The root grotto at the Briarwood end of the Goblin Underway. A 24 m bowl round a throne of satchels. **Mana.** 2 Miststones, half buried in spoons.

**How it starts.** It need not. An audience is a conversation (Volume 2). It becomes a fight if you strike anyone in court, take from the heap, or say yes when he asks whether you would like to.

| Phase | HP | What he does | What wins it |
|---|:---:|---|---|
| **1. Audience** | 14 → 8 | *Royal Bash*, *Sack Swing*, and *Taxes*: he reaches into your satchel for the dearest thing and it goes into the sack, where you can see it. | **Every 3 damage shakes one taxed item back out.** Move past 2.2 m to break the reach. The Safe Pocket is invisible to him, as to every goblin. |
| **2. Loose Things** | 7 → 1 | The sack splits. He is lighter and faster (3.8 m/s), throws *Flung Treasure*, and calls two Scavengers who do nothing but pick up what he throws. | **Aether Snare** while he is off balance after a throw. If his crown is knocked off (any Nova, or a staff thrust from behind), he stops fighting for 4 s to look for it. |
| **3. Silence** | 0 | The rattling stops. He sits down on the sack and yields. | Nothing. Lower the staff. |

**Rules.** He never dies and never leaves with your things: all taxed items come back when he yields, and if you flee or fall they are in **Burrow 3**. Sound carries this fight. The rattle speeds up before every attack, so it can be read with the screen off. **Leave the flat thing at the bottom of the sack alone.** It does not rattle, he does not mention it, and this document does not say what it is.

| Spell | Use it for |
|---|---|
| Arcane Bolt | Steady. Three hits shake an item loose. |
| Aether Surge | Two hits shake an item loose, with one to spare. |
| Arcane Aegis | Stops the Bash, the Swing and the treasure. Does not stop Taxes: that is not a blow. |
| Phase Blink | Breaks Taxes. Poor against the Swing: walk instead. |
| Aether Snare | Best after a throw in phase 2. |
| Starlight Nova | Knocks off the crown. Breaks the Swing. |

**Drops.** Fractured Crown 10% · Spoon Crown 25% · Aetherite Fragment ×2 100% · Cobalt Mirror 50% · **Rattlebag's Royal Rattle** (`trophy_rattlebag_rattle`, epic) 100%

### 4.11 King Rattlebag's Floppy-Scrap Walker (BOSS)

`floppy_scrap_walker` · folk name *the Big Bright Door* · model `boss_goblin_scrap_walker_v4`

> The Clickers built their king a throne that walks, out of black shell and stolen kettles. It was meant to go left as well.

| Habitat | Ring | HP | Speed, calm / roused (m/s) | Notices at | Poise | When snared |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Floppy Badlands | 3 | 36 | 1.6 / 2.4 | 30 m | Anchored | 1.3 m/s |

| Attack | Kind | Telegraph | Damage | Shape |
|---|---|:---:|:---:|---|
| Mace Slam | area | **1.45 s** | 30 | 3 m circle |
| Stomp | area | **1.25 s** | 24 | 2.6 m circle under the raised leg |
| Shield Shove | lane | **1.10 s** | 22 | 4 m, 3.2 m wide |
| Stew Volley | shot | **0.90 s** | 14 | three dumplings from the furnace mouth. Flies at 5.5 m/s |
| Royal Charge | lane | **1.45 s** | 36 | 14 m, 3.6 m wide |
| Boil-Over | room | **2.60 s** | 32 | the floor scalds. Three scrap heaps stay dry |

**Lair.** World `(-670, 130)`.

**Where.** A dry lake bed in the Ancient Floppy Badlands, 36 m across, with three scrap heaps and four half-buried shell slabs tall enough to hide behind. **Mana.** 3 Miststones. **Opens after** the King has been beaten or befriended once.

| Phase | HP | What it does | What wins it |
|---|:---:|---|---|
| **1. The Legs** | 36 → 25 | *Mace Slam*, *Stomp*. The shield arm covers its front. | A leg hangs in the air for 1.2 s before each Stomp. **Aether Snare on the spot where it will land** tangles it: the Walker kneels, **Exposed** for 5 s (double damage). |
| **2. The Pot** | 24 → 13 | Two Tinkerers climb out to mend it. The furnace mouth opens for *Stew Volley*. *Shield Shove* if you crowd it. | **Aether Surge into the open mouth** puts the fire out: Exposed for 4 s. Clear the Tinkerers first or they mend 1 HP every 3 s each. |
| **3. The Throne** | 12 → 0 | The King takes the levers himself. *Royal Charge*, then *Boil-Over* after every third charge. | Stand in front of a slab and move late. A charge into a slab leaves it Exposed for 6 s. During *Boil-Over*, get up on a heap: **Phase Blink** reaches one from 4.5 m, and walking reaches one from anywhere in time. |

**Ending.** It falls apart a piece at a time over ten seconds. The King climbs out of the last piece without a scratch and asks who is going to pay for this. The throne shutter is still opening and closing by itself.

**It cannot turn left.** This is true, consistent and never explained by the game. Players who notice may circle it to their hearts' content.

| Spell | Use it for |
|---|---|
| Arcane Bolt | Clangs off the shield. Good on Tinkerers and on an Exposed Walker. |
| Aether Surge | Into the furnace mouth in phase 2. |
| Arcane Aegis | Holds against anything here, one hit at a time. |
| Phase Blink | Up onto a scrap heap, or out of a charge lane. |
| Aether Snare | Under the raised leg in phase 1. |
| Starlight Nova | Clears both Tinkerers at once. Does not move the Walker. |

**Drops.** Silver Shutter 100% · Voidglass Fragment ×2 100% · Aether Focus 50% · Scroll of Chain Surge 25% · **Throne Shutter** (`trophy_throne_shutter`, legendary) 100%

---

## 5. Oracle Bastion & Moonfall Undead

Two kinds of people still keeping a promise. The Bastion acts only on what it has seen. Moonfall has not been told it may stop. **Shared language:** everything here is courteous first. There is a halt, a bow, a bar of music, and then the blow.

### 5.1 Oracle Warden

`oracle_warden` · folk name *a Tin-auntie* · model `oracle_warden_v2` · **shipped** as `Warden`

> Each swears the oath to one floor, by name. Off that floor the oath has no words left in it, and neither do they.

| Habitat | Ring | HP | Speed, calm / roused (m/s) | Notices at | Poise | When snared |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Oracle's Bastion | 2 | 3 | 1.1 / 2.6 | 16 m | Light | 0.4 m/s |

**Temper.** Neutral until struck, or until it witnesses a theft.

| Attack | Kind | Telegraph | Damage | Shape |
|---|---|:---:|:---:|---|
| Halberd | melee | **0.61 s** | 22 | 2.3 m reach |

**Behaviour.** Shipped behaviour, unchanged. Acts only on what it **saw**. Never takes the stairs. The vault pair (Sigrun and Thane) have 4 HP and walk at 2.8 when angry. Hurting one costs 80 Standing and felling one a further 140, so treat every number here as a reason to leave.

**Tell.** *"Halt."* The visor turns from amber to red, then the halberd lifts.

| Spell | What it does here |
|---|---|
| Arcane Bolt | Harms it. That is assault, with a bounty. |
| Aether Surge | Same crime, louder. |
| Arcane Aegis | The honest answer: hold it up and walk to the stairs. |
| Phase Blink | Breaks line of sight and crosses the rope. |
| Aether Snare | **Harms nobody, so nobody takes offence.** The intended emergency exit. |
| Starlight Nova | Counts as a blow against every Warden in 4.5 m. Think first. |

**Drops.** **None from violence.** A felled Vault Warden leaves only its vault seal (shipped pickup). *Warden's Tin Whistle* (`trophy_warden_whistle`) is a gift from Captain Stane on reaching **Trusted**.

### 5.2 Vault Inquisitor

`vault_inquisitor` · folk name *the Second Question* · model `enemy_oracle_inquisitor_v4`

> The Wardens ask you to stop. The Inquisitor asks why you came, and writes the answer down before you give it.

| Habitat | Ring | HP | Speed, calm / roused (m/s) | Notices at | Poise | When snared |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Oracle's Bastion | 2 | 5 | 1.1 / 2.8 | 16 m | Heavy | 1.0 m/s |

**Temper.** Appears only in a raid you entered Wanted, or after a second witnessed theft.

| Attack | Kind | Telegraph | Damage | Shape |
|---|---|:---:|:---:|---|
| Glaive Sweep | melee | **0.80 s** | 24 | 2.6 m reach, wide arc |
| Writ of Stillness | area | **1.40 s** | – | 3 m seal for 5 s. No blink may begin or end inside it |

**Behaviour.** Unlike a Warden it **does** use the stairs, slowly, and always announces itself from the floor below. The Writ takes no health. It shuts one door, and the seal is drawn in light on the floor so you can see exactly which.

**Tell.** A quill scratch and a raised palm for the Writ. The glaive draws a full bright arc before it moves.

| Spell | What it does here |
|---|---|
| Arcane Bolt | Assault on the Order. Costs Standing like any other blow. |
| Aether Surge | The same. |
| Arcane Aegis | Turns the sweep, and leaves the glaive low for 1 s. |
| Phase Blink | Refused inside a Writ: the cast fails before mana is spent, with reason `sealed`. |
| Aether Snare | Harmless and legal. 3.5 s is a flight of stairs. |
| Starlight Nova | Breaks a Writ being written. Also an assault. |

**Drops.** **Unsigned Writ** (`trophy_unsigned_writ`, rare) 25% Taking it is noticed: +80 g on your bounty.

### 5.3 Grand Library Tome-Golem

`tome_golem` · folk name *the Returns Desk* · model `enemy_library_sentinel_v4`

> Three thousand books agreed, once, to stand up. They have not agreed on anything since, which is why it walks like that.

| Habitat | Ring | HP | Speed, calm / roused (m/s) | Notices at | Poise | When snared |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Oracle's Bastion | 2 | 7 | 0.8 / 2.0 | 9 m | Heavy | 0.7 m/s |

**Temper.** Asleep until a spell strikes a shelf, or somebody sprints past it carrying a Codex Folio.

| Attack | Kind | Telegraph | Damage | Shape |
|---|---|:---:|:---:|---|
| Closed Volume | area | **1.25 s** | 24 | 2.4 m circle |
| Loose Pages | shot | **0.95 s** | 10 | three pages in a fan. Flies at 5.5 m/s |

**Behaviour.** It wants the book back, not you. Set the Folio down on any reading desk and it shelves it and goes to sleep. Striking it is not assault: it is furniture. Its armour is orbiting tablets, and there is a gap in the orbit every 3 s.

**Tell.** Every book in the room opens at once. The tablets lock together before a slam.

| Spell | What it does here |
|---|---|
| Arcane Bolt | Through the orbit gap only. Otherwise a tablet takes it. |
| Aether Surge | Breaks one tablet for good. Four of them, then the core is bare. |
| Arcane Aegis | Pages scatter on it. |
| Phase Blink | Through the orbit, to staff range. |
| Aether Snare | Slows the orbit as well as the golem: the gap lasts three times as long. |
| Starlight Nova | Blows the tablets outward for 4 s. The core takes double. |

**Drops.** Oracle Codex Folio 20% · Wax-Bound Grimoire 50% · **Overdue Slip** (`trophy_overdue_slip`, rare) 25% The slip is certain the first time you return its book instead of fighting.

### 5.4 Skeleton Sentinel

`skeleton_sentinel` · folk name *a Nameless* · model `skeleton_sentinel_v4` · **shipped** as `Guard`

> They were told to hold their posts until relieved. The abbey sank that night, and the relief was in it.

| Habitat | Ring | HP | Speed, calm / roused (m/s) | Notices at | Poise | When snared |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Moonfall Ruins, Sunken Crypts, Root-Hollow | 2–3 | 2 | 1.5 / 2.3 | 10 m | Light | 0.3 m/s |

| Attack | Kind | Telegraph | Damage | Shape |
|---|---|:---:|:---:|---|
| Watchman's Swing | melee | **0.60 s** | 18 | 2.15 m reach |

**Behaviour.** Shipped patrol. Two hits put it down for 8 s and then it gets up, because the order still stands. It drops loot once per raid only. Its beat keeps Glitch Wraiths out, so clearing a patrol can make a place worse.

**Tell.** Jaw clacks in eights. The blade goes back and the sockets flare.

| Spell | What it does here |
|---|---|
| Arcane Bolt | Two. |
| Aether Surge | One. |
| Arcane Aegis | Turns the swing. |
| Phase Blink | Slip past the beat. It gives up 13 m from its post. |
| Aether Snare | Walk away. It will not hold a grudge. |
| Starlight Nova | Breaks the swing. Two Novas, two skeletons. |

**Drops.** Pilgrim Bell 20% · Miststone Fragment ×2 30% · **Sentinel's Jaw** (`trophy_sentinel_jaw`, common) 10%

### 5.5 Voidglass Hollow Knight

`voidglass_hollow_knight` · folk name *Nobody, in Armour* · model `enemy_voidglass_knight_v4`

> The armour was kept and the knight was not. It is still very well mannered, and it still bows first.

| Habitat | Ring | HP | Speed, calm / roused (m/s) | Notices at | Poise | When snared |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Sunken Crypts | 3 | 8 | 1.2 / 2.6 | 12 m | Heavy | 0.9 m/s |

| Attack | Kind | Telegraph | Damage | Shape |
|---|---|:---:|:---:|---|
| Clean Cut | melee | **0.95 s** | 30 | 2.6 m greatsword arc |
| Hollow Lunge | lane | **1.05 s** | 26 | 6 m thrust, 1.8 m wide |

**Behaviour.** A duel. It bows, and until its bow is finished it will not strike. Spells slide off voidglass: an Arcane Bolt from the front is returned along its own path at 6 m/s for 10 damage. It is open for 1.4 s after each lunge, when the glass is bare.

**Tell.** The empty helm tips. The blade draws a line of light along the exact path it will take.

| Spell | What it does here |
|---|---|
| Arcane Bolt | Comes back at you from the front. Fine during the 1.4 s opening. |
| Aether Surge | Cracks a plate: from then on that side no longer returns bolts. |
| Arcane Aegis | Turns the cut and opens it for the full 1.4 s. |
| Phase Blink | Behind it after the lunge. Do not blink away: it lunges further than you go. |
| Aether Snare | Halves the length of a lunge. |
| Starlight Nova | Rings the armour like a bell: no bolts returned for 4 s. |

**Drops.** Voidglass Fragment 45% · Void Prism 6% · **Empty Gauntlet** (`trophy_empty_gauntlet`, epic) 25%

### 5.6 Biting Grimoire Mimic

`biting_grimoire` · folk name *a Cross Book* · model `enemy_grimoire_mimic_v4`

> It was read aloud, badly, by someone who then dog-eared a page. It has not trusted hands since.

| Habitat | Ring | HP | Speed, calm / roused (m/s) | Notices at | Poise | When snared |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Oracle's Bastion, Sunken Crypts | 2–3 | 2 | 0.0 / 3.2 | 2.6 m | Light | 0.5 m/s |

| Attack | Kind | Telegraph | Damage | Shape |
|---|---|:---:|:---:|---|
| Snap Shut | melee | **0.75 s** | 14 | 1.4 m reach, flapping leap |

**Behaviour.** Lies among real books. Reach for it or pass within 2.6 m and it flies at you, bites, lands, and has to catch its breath for 1.5 s. Killing one in the Library is not a crime. The librarians are, if anything, relieved.

**Tell.** **Before:** its ribbon twitches every 4 s, and it is the only book on the shelf with no dust. **During:** the covers open wide and it riffles all its pages at once.

| Spell | What it does here |
|---|---|
| Arcane Bolt | Two, or one while it is panting. |
| Aether Surge | One, but mind the shelves: a stray Surge wakes the Tome-Golem. |
| Arcane Aegis | It bites the ward and bends its corners. 2 s stun. |
| Phase Blink | Rarely worth the mana. |
| Aether Snare | Holds it shut. |
| Starlight Nova | Reveals every cross book in 4.5 m, and swats them. |

**Drops.** Wax-Bound Grimoire 35% · Ash Scroll 40% · **Bitten Bookmark** (`trophy_bitten_bookmark`, common) 10%

### 5.7 Moonfall Crypt-Lich

`moonfall_crypt_lich` · folk name *the Precentor* · model `enemy_moonfall_lich_v4`

> He led the singing at Moonfall Abbey. He is still leading it, and he is furious with whoever keeps coming in late.

| Habitat | Ring | HP | Speed, calm / roused (m/s) | Notices at | Poise | When snared |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Sunken Crypts | 3 | 9 | 0.9 / 1.8 | 14 m | Heavy | 0.6 m/s |

| Attack | Kind | Telegraph | Damage | Shape |
|---|---|:---:|:---:|---|
| Falling Moon | area | **1.40 s** | 22 | 2.5 m circle under you, then two more in a line |
| Soul Verse | shot | **0.90 s** | 16 | one slow green flame, turns gently for its first 2 m. Flies at 5.5 m/s |

**Behaviour.** He sings, and every fourth bar he raises a fallen Sentinel, two at most. His lantern (2 HP, floating at his left) holds the tune. Break it and he stops raising anyone and takes double damage for 6 s while he hums, trying to find the note.

**Tell.** The verse itself: attacks always fall on the last beat of the bar. A pale disc and a column of light mark each Falling Moon.

| Spell | What it does here |
|---|---|
| Arcane Bolt | Two for the lantern. That is the opening move. |
| Aether Surge | One for the lantern. Then everything else into him. |
| Arcane Aegis | Holds through all three moons if raised on the first. |
| Phase Blink | Blink across the line of moons, not along it. |
| Aether Snare | Keeps the raised Sentinels off you. He barely moves anyway. |
| Starlight Nova | Breaks the song: the current bar is lost and the raising with it. |

**Drops.** Moonbone Idol 30% · Scroll of Time-Stop Ward 10% · Voidglass Fragment 40% · **The Precentor's Page** (`trophy_precentors_page`, epic) 25%

### 5.8 Astral Archon Sentinel (BOSS)

`astral_archon` · folk name *the Eighth Chair* · model `boss_astral_archon_v4`

> The scholars built it to ask one question of anybody who came for the sky. They have forgotten the question, and it has not.

| Habitat | Ring | HP | Speed, calm / roused (m/s) | Notices at | Poise | When snared |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Observatory Ridge | 3 | 40 | 0.0 / 2.4 | 30 m | Anchored | 1.3 m/s |

**Temper.** Asleep under the Observatory Dome. Wakes for the Sector-Zero Astrolabe, or for the first blow.

| Attack | Kind | Telegraph | Damage | Shape |
|---|---|:---:|:---:|---|
| Noon and Midnight | melee | **0.95 s** | 30 | both halberds, 3 m reach |
| Crescent Cast | lane | **1.15 s** | 26 | a thrown crescent, out and back along one line |
| Orbit | area | **1.60 s** | 24 | 3 m circle round the Archon |
| Named Star | shot | **0.95 s** | 16 | one star per constellation still lit. Flies at 6 m/s |
| Eclipse | room | **3.00 s** | 40 | the whole dome. Four orrery planets cast safe shadows |

**Lair.** World `(110, -694)`.

**Where.** Under the Observatory Dome on the Alpine Observatory Ridge, a 32 m floor inlaid with a star chart. Four stone planets stand on the orrery rails. **Mana.** 4 Miststones, one behind each planet.

**This is a trial, not a hunt.** The Starlit Moor stays empty, as Volume 3 asks. The Archon is as far as the scholars' road goes, and it does not wake for passers-by. A **Trusted** wizard is given one free warning blow, which does no harm.

| Phase | HP | What it does | What wins it |
|---|:---:|---|---|
| **1. The Reading** | 40 → 28 | *Noon and Midnight*, *Crescent Cast*. The crescent goes out and comes back along the same line. | Step off the line twice. When the crescent is out, its back is bare: Exposed until it returns (2.4 s). |
| **2. The Chart** | 27 → 14 | Three constellations light on the floor. Each lit one adds a *Named Star*. *Orbit* keeps you off it. | Stand on a constellation and cast **Starlight Nova** to put it out. All three out: Exposed for 6 s. Without the Nova, three Arcane Bolts into its brightest star do the same. |
| **3. The Eclipse** | 13 → 0 | *Eclipse* every 20 s, the planets moving one place round each time. | Be in a planet's shadow. One is always within a 6 m walk. An **Arcane Aegis** also holds. After each Eclipse it is dim and Exposed for 5 s. |

**Ending.** It kneels, grounds both halberds and asks its question. The words are the player's own first journal line. It then goes back to sleep, and will test you again another night.

| Spell | Use it for |
|---|---|
| Arcane Bolt | Three into a brightest star, if you lack the Nova. |
| Aether Surge | For the Exposed windows: 4 damage each. |
| Arcane Aegis | Holds through one Eclipse if you are caught out. |
| Phase Blink | Planet to planet, late. |
| Aether Snare | Slows a crescent in flight to a crawl. |
| Starlight Nova | Puts out a constellation from inside it. |

**Drops.** Astral Heart 100% · Astral Ward Grimoire 35% · Starbloom Lily ×2 100% · Scroll of Time-Stop Ward 40% · **The Archon's Question** (`trophy_archons_question`, legendary) 100%

---

## 6. Wilderness & Cavern Guardians

Most of these would rather be left alone, and leaving them alone is usually worth something. **Shared language:** the place goes quiet first. Birds, frogs and crickets stop before anything moves.

### 6.1 Briarwood Root-Walker

`briarwood_root_walker` · folk name *the Lean* · model `enemy_briar_treant_v4`

> The trees lean in to hide you. This one has been hiding something so long that it has forgotten it can stop.

| Habitat | Ring | HP | Speed, calm / roused (m/s) | Notices at | Poise | When snared |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Briarwood Deep, Root-Hollow | 2 | 6 | 0.8 / 1.8 | 8 m | Heavy | unaffected |

**Temper.** Ignores anyone who only walks. Wakes if you forage within 6 m of it or strike a tree near it.

| Attack | Kind | Telegraph | Damage | Shape |
|---|---|:---:|:---:|---|
| Root Sweep | area | **1.15 s** | 20 | 2.3 m circle |
| Reaching Root | lane | **1.10 s** | 16 | 7 m furrow, 1.6 m wide |

**Behaviour.** Slow, strong and easily left. While its feet are planted it mends 1 HP every 4 s, so half measures do not work. Lift it off its roots and the healing stops. Step back 15 m and it stands down, and it does not follow anyone onto stone.

**Tell.** Every bird stops. The hollow face lights, and earth humps up along the line of a Reaching Root.

| Spell | What it does here |
|---|---|
| Arcane Bolt | Slower than its healing if you dawdle. |
| Aether Surge | The way to do it: three in quick succession. |
| Arcane Aegis | Holds against either root. |
| Phase Blink | Leaves it standing there. It takes 2 s to turn. |
| Aether Snare | Nothing. You are trying to root a tree. |
| Starlight Nova | **Uproots it:** no healing and double damage for 4 s. |

**Drops.** Secluded Gloomroot 40% · Verdant Fragment ×2 50% · **Listening Knot** (`trophy_listening_knot`, rare) 25%

### 6.2 Fen Lantern-Stalker

`fen_lantern_stalker` · folk name *the Kind Light* · model `enemy_fen_stalker_v4`

> If you are lost in the fen and see a lamp, look for the post. A lamp with no post has come to find you.

| Habitat | Ring | HP | Speed, calm / roused (m/s) | Notices at | Poise | When snared |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Emerald Fen, Moonfall Ruins | 1–2 | 3 | 1.2 / 3.0 | 13 m | Light | 0.4 m/s |

| Attack | Kind | Telegraph | Damage | Shape |
|---|---|:---:|:---:|---|
| Bough Snatch | lane | **0.90 s** | 18 | 4 m reach, 1.6 m wide |

**Behaviour.** Stands in the reeds holding out a lamp, and drifts back as you approach so that you follow it off the boardwalk. It strikes only once you are within 4 m or have turned away. Put its lamp out and it is just a frightened thing made of willow.

**Tell.** **Before:** real lamps stand on posts and burn amber. This one sways, burns green-white, and the crickets are silent round it. **During:** the lamp dips and goes out half a second before the arm comes.

| Spell | What it does here |
|---|---|
| Arcane Bolt | One on the lamp puts it out: it flees for 10 s. |
| Aether Surge | Two damage on the body, or one lamp and a wasted point. |
| Arcane Aegis | Turns the snatch. |
| Phase Blink | Gets you back to the boards. |
| Aether Snare | Best while it is backing away and thinks it is safe. |
| Starlight Nova | Shows its whole shape against the reeds, and puts the lamp out. |

**Drops.** Starbloom Lily 15% · Moonveil Mushroom 40% · **Lamp Without a Post** (`trophy_postless_lamp`, uncommon) 10%

### 6.3 Ancient Moss Golem

`ancient_moss_golem` · folk name *the Mender* · model `monster_moss_golem_v4`

> When the ground is hurt, it sits on the place until the ground forgets. This can take a year, and it has nowhere else to be.

| Habitat | Ring | HP | Speed, calm / roused (m/s) | Notices at | Poise | When snared |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Emerald Fen, Herbalist Valley, Root-Hollow | 1–2 | 8 | 0.7 / 1.7 | 7 m | Anchored | unaffected |

**Temper.** Never starts a fight. Objects to being struck, and to anyone siphoning within 5 m of it.

| Attack | Kind | Telegraph | Damage | Shape |
|---|---|:---:|:---:|---|
| Two-Handed Pat | area | **1.30 s** | 20 | 2.8 m circle |
| Skipping Stone | shot | **1.10 s** | 14 | one boulder, rolls to 8 m. Flies at 6 m/s |

**Behaviour.** The only creature that closes seams. **Leaving it alone is the good play:** a region with a living golem heals one drained spot per raid, which keeps the Wraiths away. Rare herbs grow on its back and can be picked while it dozes, if you walk. The golem that waters the glade is never hostile, whatever the player does.

**Tell.** A hum below hearing, then rain-smell and falling pebbles. Both arms go all the way up before they come down.

| Spell | What it does here |
|---|---|
| Arcane Bolt | It looks at you. 1 damage and a bad conscience. |
| Aether Surge | Hurts. Nothing here is worth 96 mana. |
| Arcane Aegis | Holds against the Pat. It seems pleased for you. |
| Phase Blink | Leaves. It will not follow past 12 m. |
| Aether Snare | Nothing. It was not going anywhere. |
| Starlight Nova | Shakes loose the herbs on its back, and wakes it. |

**Drops.** Moonveil Mushroom ×2 60% · Glowing Aether Fern 15% · **Moss Golem Core** (`trophy_moss_golem_core`, epic) 25%

### 6.4 Arcane Mimic Chest

`arcane_mimic_chest` · folk name *the Hungry Box* · model `monster_mimic_chest_v4`

> A chest that was left empty for too long and took it personally.

| Habitat | Ring | HP | Speed, calm / roused (m/s) | Notices at | Poise | When snared |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Lantern Harbor, Moonfall Ruins, Crystal Cavern Mines, Sunken Crypts | 1–3 | 4 | 0.0 / 3.2 | 2.6 m | Light | 0.5 m/s |

| Attack | Kind | Telegraph | Damage | Shape |
|---|---|:---:|:---:|---|
| Lid | melee | **0.80 s** | 18 | 1.6 m reach |
| Hop and Clap | area | **1.20 s** | 18 | 2 m circle |

**Behaviour.** Holding `F` on it for the usual 0.65 s starts its windup instead of opening it, and letting go early still gives you the full 0.80 s. It never eats what you carry. Everything it was pretending to hold is really in there. No more than one per region per raid, and never inside a Waystone ring.

**Tell.** **Before:** the prompt reads *Open Chest*, where real ones give their name (*Abbot's Chest*). The keyhole follows you, and the ground round it is swept. **During:** the lid lifts, teeth first, with a long creak.

| Spell | What it does here |
|---|---|
| Arcane Bolt | Fire one before you open anything nameless. |
| Aether Surge | Two and it is over. |
| Arcane Aegis | It bites the ward and chips a tooth: 2 s stun. |
| Phase Blink | Out of the clap. |
| Aether Snare | Stops the hopping, which is most of it. |
| Starlight Nova | Reveals it from 4.5 m, asleep. Cheaper than being bitten. |

**Drops.** Aetherite Fragment 50% · Aether Focus 10% · Mana Phial 50% · **Mimic Fang** (`trophy_mimic_fang`, rare) 10%

### 6.5 Fen Slime King

`fen_slime_king` · folk name *His Dampness* · model `monster_fen_slime_king_v4`

> Nobody crowned him. The crown fell in the fen, he rose under it, and the toads took it as settled.

| Habitat | Ring | HP | Speed, calm / roused (m/s) | Notices at | Poise | When snared |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Emerald Fen, Herbalist Valley | 1 | 10 | 1.0 / 2.0 | 8 m | Heavy | 0.7 m/s |

| Attack | Kind | Telegraph | Damage | Shape |
|---|---|:---:|:---:|---|
| Royal Visit | area | **1.25 s** | 20 | hops up to 5 m, 2.6 m circle where he lands |
| Damp Regards | shot | **0.90 s** | 8 | one blob. A hit slows your walk by a quarter for 2 s. Flies at 4.5 m/s |

**Behaviour.** A cheerful first elite. At 6 HP and again at 3 he splits off two 1 HP slimelets. The key and whatever else he has swallowed are visible inside him, so you can see the reward before you decide. He eats items left on the ground, and gives them all back when he pops.

**Tell.** He squashes flat, the crown wobbles, and a shadow ring slides to where he will land. A long rubbery creak.

| Spell | What it does here |
|---|---|
| Arcane Bolt | Steady work. Always hits: he is mostly target. |
| Aether Surge | Skips a split if it takes him past the threshold in one blow. |
| Arcane Aegis | He bounces off it and lands on his crown. 2 s stun. |
| Phase Blink | Under the hop, not away from it. |
| Aether Snare | Pins the slimelets. He himself only hops half as far. |
| Starlight Nova | Clears the slimelets in one cast. Save it for each split. |

**Drops.** Verdant Fragment ×2 100% · River Charm 50% · Fractured Crown 2% · **Royal Jelly** (`trophy_royal_jelly`, rare) 25%

### 6.6 Cavern Amethyst Basilisk

`amethyst_basilisk` · folk name *Old Unblinking* · model `enemy_crystal_basilisk_v4`

> Miners say it turns you to stone. It does not. It only looks at you until you can't think of a reason to move.

| Habitat | Ring | HP | Speed, calm / roused (m/s) | Notices at | Poise | When snared |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Crystal Cavern Mines | 3 | 7 | 1.3 / 2.8 | 10 m | Heavy | 1.0 m/s |

| Attack | Kind | Telegraph | Damage | Shape |
|---|---|:---:|:---:|---|
| The Long Look | area | **1.55 s** | 24 | 40 degree cone, 7 m long. A hit halves your walk for 1.5 s |
| Tail | melee | **0.75 s** | 16 | 2.4 m reach behind it |

**Behaviour.** The Look is about **where you stand, never where your camera points**. Any pillar, cart or crystal blocks it. It is short-sighted and turns slowly, and the crystals on its back are real: stagger it and one can be siphoned for 28 mana.

**Tell.** Its eyes light and the cone fills from its nose outward with rising dust. A singing-glass note climbs and stops just before it lands.

| Spell | What it does here |
|---|---|
| Arcane Bolt | Chips. The scales are thick at the front: 1 at most. |
| Aether Surge | 2 anywhere. Aim for the flank. |
| Arcane Aegis | Reflects the Look: it stares at itself for 3 s, staggered. **The best answer.** |
| Phase Blink | Behind it, but mind the Tail. |
| Aether Snare | Slows its turn, so the cone cannot follow you. |
| Starlight Nova | Cracks a spine loose and breaks the Look. |

**Drops.** Aetherite Fragment ×2 60% · Astral Heart 4% · **Unblinking Eye** (`trophy_unblinking_eye`, epic) 25%

### 6.7 Amethyst Basin Wyrm (BOSS)

`amethyst_wyrm` · folk name *the Seam-Singer* · model `boss_amethyst_wyrm_v4`

> The miners followed the richest vein down for forty years. Then the vein turned round to see who it was.

| Habitat | Ring | HP | Speed, calm / roused (m/s) | Notices at | Poise | When snared |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Crystal Cavern Mines | 3 | 44 | 0.0 / 3.0 | 40 m | Anchored | 1.7 m/s |

| Attack | Kind | Telegraph | Damage | Shape |
|---|---|:---:|:---:|---|
| Breach | area | **1.75 s** | 32 | 3.4 m circle, dust and tremor first |
| Crystal Rain | area | **1.20 s** | 14 | five 1.8 m circles, never overlapping |
| Shard Breath | area | **1.65 s** | 26 | 50 degree cone, 9 m long |
| Tail Furrow | lane | **1.15 s** | 24 | 10 m, 3.2 m wide |
| Closing Coil | room | **2.80 s** | 38 | a ring of body draws in. One gap, lit from behind |

**Lair.** World `(-560, -510)`.

**Where.** The Amethyst Basin at the bottom of the Crystal Cavern Mines. A 44 m bowl of dark water a hand deep, five rock shelves, mine-cart rails across the middle. **Mana.** 4 Miststones on the shelves, and the Wyrm itself (see below).

**You siphon the boss.** Six crystals grow along its back and stop all damage to the length beneath them. While it lies stunned, `Hold F` on one: a full siphon (1.8 s) gives 25 mana and strips that plate. This is the game's core verb used in anger, and nobody should finish this fight short of mana.

| Phase | HP | What it does | What wins it |
|---|:---:|---|---|
| **1. The Vein** | 44 → 31 | *Breach* under you, then *Tail Furrow*. | Stand near a rock shelf and leave it at the last moment. A Breach that comes up under rock stuns it for 6 s: siphon a plate, then hit what is bare (Exposed). |
| **2. The Song** | 30 → 16 | It rears in the middle and sings: *Shard Breath* with *Crystal Rain*, in time with each other. | The rain falls on the beat and the breath on the bar. **Arcane Aegis** facing the breath turns it back up its throat: Exposed for 5 s. **Phase Blink** crosses the cone sideways. |
| **3. The Coil** | 15 → 0 | *Closing Coil*. Its body draws in round you, one gap, warm light behind it. | Walk to the gap. **Aether Snare on the coil** slows it to about half and widens the time. Once outside, its whole flank is bare and Exposed for 6 s. |

**Free-camera note.** This is the hardest boss to read in first person, because it is longer than the view. The gap in *Closing Coil* is therefore marked four ways: warm light, a draught sound from that side, a HUD arrow, and the water flowing toward it.

**Ending.** It stops singing, listens, and goes back into the rock. The vein where it lay is a new crystal seam next raid.

| Spell | Use it for |
|---|---|
| Arcane Bolt | Pops falling crystals before they land. |
| Aether Surge | For bare flank only. Plates stop it completely. |
| Arcane Aegis | Turns the Shard Breath back on it. |
| Phase Blink | Sideways across the breath cone. |
| Aether Snare | On the coil, to widen the gap. |
| Starlight Nova | Shatters rain within 4.5 m. Does nothing to the body. |

**Drops.** Astral Heart 100% · Aetherite Fragment ×3 100% · Void Prism 50% · Voidglass Fragment 100% · **Wyrm's Overtone** (`trophy_wyrm_overtone`, legendary) 100%

### 6.8 Elder Fen Bog-Titan (BOSS)

`elder_fen_bog_titan` · folk name *the Island* · model `boss_fen_bog_titan_v4`

> There is a small island in the fen with a shrine and a willow on it. It is on every map, in a slightly different place.

| Habitat | Ring | HP | Speed, calm / roused (m/s) | Notices at | Poise | When snared |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Emerald Fen | 3 | 40 | 0.6 / 1.6 | 24 m | Anchored | 0.9 m/s |

**Temper.** An island with a shrine on it. Wakes only if all three sour nails in its shell are disturbed.

| Attack | Kind | Telegraph | Damage | Shape |
|---|---|:---:|:---:|---|
| Shell Drop | area | **1.60 s** | 30 | 3.4 m circle round it |
| Head Ram | lane | **1.35 s** | 28 | 8 m, 3.2 m wide |
| Willow Lash | melee | **0.95 s** | 20 | 3.5 m reach on the willow side |
| Spore Lamps | shot | **0.95 s** | 10 | four drifting lights. Flies at 4.5 m/s |
| Reed Tide | room | **2.60 s** | 24 | a wave across the arena. Two gaps, marked by standing reeds |

**Lair.** World `(290, 180)`.

**Where.** It *is* a place: the shrine island in the Emerald Fen. The arena is the 40 m of shallows round it. **Mana.** 4 Miststones on the drowned steps. The Fen is a Ring 1 region and this is a Ring 3 fight, so it **cannot be started by accident**.

**How it starts.** Three black nails of sour ground stand in its shell. Each takes a 3 s `Hold F`. After the first, the island hums. After the second, the frogs leave and the HUD says *The island is awake.* Only the third begins the fight, and stopping at two is always allowed.

| Phase | HP | What it does | What wins it |
|---|:---:|---|---|
| **1. The Shell** | 40 → 28 | *Head Ram*, *Shell Drop*. The shell stops everything. | Bait the ram into the drowned steps. Its head sticks: Exposed for 5 s. |
| **2. The Garden** | 27 → 14 | *Willow Lash* on one side, *Spore Lamps* on the other. It heals 1 HP every 5 s while its lamps are lit. | Stay on the shrine side. **Starlight Nova** puts out every lamp in 4.5 m. With all four out it sags: Exposed for 5 s. |
| **3. The Tide** | 13 → 0 | *Reed Tide*, twice in a row, then a long rest. | Stand where the reeds stay upright. **Phase Blink** passes through a wave. After the second it is spent: Exposed for 6 s. |

**Ending: calm, not killed.** At 0 HP the last of the sourness runs out of the shell and it settles. The rewards are left on the shrine step. From then on the island is a safe place with a view, and it moves a few metres between raids.

**Leave open.** Volume 2 says Sallowmere's great willow vanished the night the village did. There is a great willow on this shell. The game should never point at it.

| Spell | Use it for |
|---|---|
| Arcane Bolt | Puts out one lamp each. |
| Aether Surge | For the head and neck while it is stuck. |
| Arcane Aegis | Turns the lash. Holds in the tide. |
| Phase Blink | Through the wave. |
| Aether Snare | Slows it to about half, which it hardly notices. Slows the lamps, which matters more. |
| Starlight Nova | Puts out every lamp within 4.5 m. |

**Drops.** Glowing Aether Fern ×2 100% · Starbloom Lily ×3 100% · Astral Heart 50% · Deep Gloomroot Tonic ×2 100% · **Pebble From the Island** (`trophy_island_pebble`, legendary) 100%

---
## 7. Who lives where

Rings come from the drawn 1,600 m map: Ring 1 is 0.74 km², Ring 2 is 0.92 km² and Ring 3 is 0.90 km². Each creature costs *threat*, and a region has a budget. Neutral creatures cost nothing.

| Region | Ring | Who lives there | Threat |
|---|:---:|---|:---:|
| Sanctuary Heart `sanctuary` | 1 | Nothing hunts here | 0 / 14 |
| Waystone Cove `waystone_cove` | 1 | 2 Goblin Scavenger | 2 / 14 |
| Emerald Fen `emerald_fen` | 1 | 1 Goblin Scavenger, 1 Goblin Thief, 2 Fen Lantern-Stalker, 1 Fen Slime King, 1 Ancient Moss Golem. **Lair:** Elder Fen Bog-Titan | 12 / 14 |
| Windmill Terrace `windmill_terrace` | 1 | Nothing hunts here | 0 / 14 |
| Lantern Harbor `lantern_harbor` | 1 | 2 Goblin Thief, 1 Arcane Mimic Chest | 7 / 14 |
| Herbalist Valley `herbalist_valley` | 1 | 2 Goblin Scavenger, 1 Goblin Snare-Trapper, 1 Fen Slime King, 1 Ancient Moss Golem | 9 / 14 |
| Oracle's Bastion `citadel` | 2 | 5 Oracle Warden, 1 Grand Library Tome-Golem, 3 Biting Grimoire Mimic | 3 / 32 |
| Root-Hollow `root_hollow` | 2 | 2 Skeleton Sentinel, 1 Goblin Scavenger, 1 Goblin Thief, 2 Aggressive Goblin (Raider), 1 Goblin Tinkerer, 1 Goblin Root-Shaman, 1 Goblin Snare-Trapper, 1 Briarwood Root-Walker, 1 Ancient Moss Golem | 22 / 32 |
| Briarwood Deep `briar_deep` | 2 | 1 Goblin Thief, 4 Aggressive Goblin (Raider), 1 Goblin Tinkerer, 1 Goblin Root-Shaman, 1 Goblin Alchemist Bomber, 1 Goblin Scrap-Brute, 1 Goblin Briar-Rat Rider, 1 Goblin Snare-Trapper, 1 Briarwood Root-Walker. **Lair:** King Rattlebag | 31 / 32 |
| Moonfall Ruins `sunken_ruins` | 2 | 3 Skeleton Sentinel, 2 Aggressive Goblin (Raider), 3 Bit-Leech Crawler, 2 Cipher Shade, 1 Checksum Pillar Mimic, 1 Fen Lantern-Stalker, 1 Arcane Mimic Chest | 25 / 32 |
| Starlit Moor `oracle_highlands` | 2 | Nothing hunts here | 0 / 32 |
| Observatory Ridge `observatory_ridge` | 2 | Nothing hunts here. **Lair:** Astral Archon Sentinel | 0 / 32 |
| Crystal Cavern Mines `crystal_mines` | 3 | 3 Cavern Amethyst Basilisk, 6 Bit-Leech Crawler, 2 Goblin Alchemist Bomber, 1 Arcane Mimic Chest. **Lair:** Amethyst Basin Wyrm | 30 / 40 |
| Sunken Crypts `sunken_crypts` | 3 | 4 Skeleton Sentinel, 1 Moonfall Crypt-Lich, 1 Voidglass Hollow Knight, 1 Glitch Wraith, 2 Syntax Gargoyle, 1 Biting Grimoire Mimic, 1 Checksum Pillar Mimic, 1 Arcane Mimic Chest | 38 / 40 |
| Floppy Badlands `floppy_badlands` | 3 | 2 Bad-Sector Automaton, 2 Hex Hound, 3 Bit-Leech Crawler, 1 Checksum Pillar Mimic, 1 Goblin Scrap-Brute, 1 Goblin Tinkerer, 1 Goblin Alchemist Bomber, 1 Goblin Briar-Rat Rider. **Lair:** King Rattlebag's Floppy-Scrap Walker | 32 / 40 |
| Sector-Zero Rift `sector_zero_rift` | 3 | 2 Bad-Sector Automaton, 2 Hex Hound, 2 Cipher Shade, 2 Syntax Gargoyle, 1 Glitch Wraith, 3 Bit-Leech Crawler. **Lair:** Hacker Man, Sector-Zero Avatar | 33 / 40 |

**Reading the table**
- Counts are for one raid. The Vault Inquisitor is absent because only a Wanted wizard meets one.
- **Quiet is content.** The Sanctuary, Windmill Terrace, the Starlit Moor and the upper Observatory road stay empty on purpose. Volume 3 says players will find the Moor's quiet harder to trust than the goblins. Let them.
- **Between regions:** nothing lives on a lantern road. Foot roads may carry one patrol of up to 4 threat drawn from the nearer region. Secret roads may carry 8.
- **Never within 20 m of a Waystone.** The five-second channel is tense enough. Creatures already chasing may follow you in.
- **Bosses are always in** (one each per raid) and never leave their arena. Walking out ends the fight and resets it after 20 s.

### How the valley pushes back

These follow the ecology in Volume 2, and make a raid's habits matter.

| If the player... | Then, for the rest of the raid... |
|---|---|
| Drains 3 or more crystals in one Ring 2 or 3 region | One extra **Glitch Wraith** gathers there, away from any walked Sentinel beat |
| Fells every Sentinel on a beat | Wraiths may cross that ground until the Sentinels rise |
| Leaves a **Moss Golem** alone | One drained spot near it closes before the next raid |
| Destroys a Moss Golem | The region's Wraith limit rises from 1 to 2 until the next raid |
| Is **Wanted** | One **Vault Inquisitor** walks the Bastion |

---

## 8. AI rules

### One machine for everything

Every new creature runs the same eight states. The four shipped kinds keep the code they have.

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> NOTICE: sees or hears you
    NOTICE --> APPROACH: 0.4 s, always audible
    APPROACH --> WINDUP: in reach, and granted a turn
    WINDUP --> STRIKE: telegraph runs out
    WINDUP --> REACT: poise broken
    STRIKE --> RECOVER
    RECOVER --> APPROACH
    REACT --> APPROACH: 0.5 s
    APPROACH --> IDLE: lost you, or past its leash
    WINDUP --> DOWN: 0 HP
    APPROACH --> DOWN: 0 HP
    RECOVER --> DOWN: 0 HP
    DOWN --> [*]
```

| State | Rule |
|---|---|
| **NOTICE** | At least 0.4 s, with a sound. Nothing attacks out of IDLE except the disguised creatures, and those have a tell *before* you are in reach |
| **APPROACH** | Never faster than 5.8 m/s, a wizard's sprint. Without a turn to attack, it circles at 3 to 5 m and looks busy |
| **WINDUP** | Length fixed on entry, including the 0.30 s for attacks from behind. It never shortens |
| **RECOVER** | At least 0.7 s for Light, 1.0 s for Heavy, 1.4 s for bosses. This is the player's turn |
| **DOWN** | Goblins go down a hole. Sentinels rise after 8 s. Everything else stays down for the raid |

### Senses

- **Sight** is the *Notices at* number, halved behind the creature, and needs a clear line. Heights more than 1.6 m apart do not count as the same level, as shipped.
- **Hearing** ignores walls at half range: a sprint carries 8 m, a cast 12 m, a siphon 10 m, a Nova 18 m.
- **Losing you:** 14 m or 4 s without a line, whichever comes later. Leash 26 m from home, then it walks back and heals.
- **A tired or wounded wizard** draws Raiders from further off, as shipped. No other creature does this.

### Groups

- The first to notice calls once. Others of its faction within 14 m join, up to three.
- **Factions do not fight each other** on sight. They do get in each other's way: flasks, charges, traps and blasts hurt anyone. That is the player's to arrange.
- The Wardens and the Court ignore each other. Nobody at the Bastion will explain this.

### Cost at 1,600 m

| Distance | What runs |
|---|---|
| Under 48 m | Everything, every tick |
| 48 to 96 m | Movement and senses at 5 Hz, no attacks |
| 96 to 160 m | Position along a beat at 1 Hz, simple mesh |
| Beyond | A row in the raid table. No node |

At most **24 awake** at once. Nothing carries a light: eyes, runes and lamps are emissive, as every shipped creature is. The v4 models have **no skeletons and no clips**. They are split into named parts, so windups are posed by turning parts in code at 15 poses a second, the way `cozy_guards.gd` already moves the Wardens.

---

## 9. Loot & trophies

- **Creatures drop nothing today.** All loot comes from chests, crystals and forage, so this needs building: roll from the raid seed, drop as a pickup, never straight into the satchel.
- **Once per creature per raid.** A Sentinel that has risen again has already paid.
- **Trophy odds:** 10% for ordinary creatures, 25% for those worth 4 threat or more and for neutral ones, 100% for bosses. Each kind's first trophy is guaranteed by the tenth kill.
- **Goblins may steal trophies**, dearest first, like anything else outside the Safe Pocket.
- **What they are for:** selling, a shelf in the Sanctuary, and quest proof. None gives combat power. Handing a Sector-Zero trophy to the Oracles gives Standing equal to a third of its value.

| Trophy | `id` | Rarity | Value | Weight | Tooltip |
|---|---|---|---:|---:|---|
| Scavenger's Sack | `trophy_scavenger_sack` | common | 20 g | 0.4 | *Volume 4* |
| Sentinel's Jaw | `trophy_sentinel_jaw` | common | 24 g | 0.5 | *Volume 4* |
| Sipper's Belly | `trophy_sipper_flask` | common | 26 g | 0.3 | A round glass belly, still a third full. The level goes down when you look away. |
| Bitten Bookmark | `trophy_bitten_bookmark` | common | 28 g | 0.1 | Red ribbon with a clean set of toothmarks. It marks a page in some other book. |
| Pretty Decoy | `trophy_pretty_decoy` | uncommon | 40 g | 0.2 | Tin, thread and one good bead. You know what it is, and you still want it. |
| Thief's Glove | `trophy_thief_glove` | uncommon | 42 g | 0.2 | *Volume 4* |
| Nearly a Kettle | `trophy_nearly_kettle` | uncommon | 45 g | 1.0 | It boils without water and pours without tipping. The lid is somewhere else, also working. |
| Raider's War Horn | `trophy_raider_horn` | uncommon | 48 g | 0.9 | *Volume 4* |
| Warden's Tin Whistle | `trophy_warden_whistle` | uncommon | 50 g | 0.1 | Given, not taken. Two notes and a rest, and somewhere above you a halberd grounds twice. |
| Unread Ribbon | `trophy_unread_ribbon` | uncommon | 52 g | 0.1 | Covered in close, careful writing. Every line begins with your initial. |
| Lamp Without a Post | `trophy_postless_lamp` | uncommon | 55 g | 0.6 | A willow-switch lamp that lights only when you are lost. It is lit now. |
| The Last Eyebrow | `trophy_last_eyebrow` | rare | 88 g | 0.1 | Singed, framed and kept in a matchbox. The label says BEFORE. |
| The Post's Lantern | `trophy_post_lantern` | rare | 90 g | 0.7 | Bent pole, cracked glass, never once late. There is a letter in the base, addressed to the rat. |
| Listening Knot | `trophy_listening_knot` | rare | 92 g | 1.1 | A knot of briarwood shaped like an ear. Whisper to it and a leaf falls, somewhere. |
| An Opinionated Hat | `trophy_opinionated_hat` | rare | 95 g | 0.8 | Mushroom, skull and moss. It leans toward whoever is wrong. |
| Mimic Fang | `trophy_mimic_fang` | rare | 98 g | 0.4 | *Volume 4* |
| Soup Helm | `trophy_soup_helm` | rare | 100 g | 2.0 | One pot, dented from both sides. It still smells of a very good Tuesday. |
| Odd Capstone | `trophy_odd_capstone` | rare | 105 g | 2.4 | Put it on any wall and count the stones. Now there is one too many. |
| Sixth Collar | `trophy_sixth_collar` | rare | 110 g | 0.5 | Six brass studs and a gap for one more. The gap is warm. |
| Royal Jelly | `trophy_royal_jelly` | rare | 115 g | 1.0 | It holds the shape of the crown perfectly. Poke it and, after a moment, it pokes back. |
| Overdue Slip | `trophy_overdue_slip` | rare | 120 g | 0.1 | Due back on a date with thirteen months in it. The fine is one memory, or two pence. |
| Unsigned Writ | `trophy_unsigned_writ` | rare | 125 g | 0.1 | An order for your arrest, correct in every detail. It is dated the day before you came. |
| The Left Bracket | `trophy_left_bracket` | epic | 195 g | 1.8 | One stone horn, curved like an open hand. It makes any sentence you say near it feel unfinished. |
| Moss Golem Core | `trophy_moss_golem_core` | epic | 200 g | 2.2 | *Volume 4* |
| Sour Pauldron | `trophy_sour_pauldron` | epic | 205 g | 2.0 | A shoulder plate with a sliding window. Behind the window it is still last week. |
| Phantom's Hem | `trophy_phantom_hem` | epic | 210 g | 0.2 | *Volume 4* |
| Unblinking Eye | `trophy_unblinking_eye` | epic | 230 g | 0.9 | Amethyst, and polished by its own stare. Turn it to the wall if you want to get anything done. |
| Empty Gauntlet | `trophy_empty_gauntlet` | epic | 240 g | 1.4 | Shake it and it shakes back, firmly, like someone who was raised well. |
| The Precentor's Page | `trophy_precentors_page` | epic | 250 g | 0.2 | One leaf of plainsong with a note rubbed out. You find you are humming up to it. |
| Rattlebag's Royal Rattle | `trophy_rattlebag_rattle` | epic | 280 g | 1.0 | *Volume 4* |
| Pebble From the Island | `trophy_island_pebble` | legendary | 500 g | 0.6 | Smooth, green and always damp. On a table it is found each morning a little nearer the door. |
| Throne Shutter | `trophy_throne_shutter` | legendary | 520 g | 2.4 | A black shell door as wide as a table. It slides. *Click.* It slides back. You do it again. |
| Wyrm's Overtone | `trophy_wyrm_overtone` | legendary | 580 g | 2.0 | A crystal that hums one note above whatever is playing. Two of them would be unbearable. |
| The Archon's Question | `trophy_archons_question` | legendary | 600 g | 1.0 | A crescent of gold with a line engraved inside the curve. It is a good question. |
| The Quiet Square | `trophy_quiet_square` | legendary | 700 g | 1.44 | A small gold-framed seal, unlit. Hold it to your ear and somebody stops talking, politely, to let you speak. |

*Ten of the Volume 4 trophies existed before this document. Eight are used here. `trophy_fen_toad_pearl` and `trophy_burrow_doorknob` belong to a staring contest and a burrow, not to a fight. New icons can share seven outlines (jar, cloth, tooth, plate, lamp, page, gem) with a faction tint.*

---

## 10. Godot data and rules

Proposed file: `game/cozy_lab/scripts/cozy_bestiary.gd`. Pure data and rules, no nodes, so a server can use it as it stands. Every number in sections 3 to 6 is generated from this table.

An attack is `[name, kind, telegraph, damage, metres to safety, shot speed]`.

```gdscript
class_name CozyBestiary
extends RefCounted
## Who can hurt the wizard, how much, and how long they must warn first.

const REACTION := 0.35
const WALK := 3.2                   ## CozyPlayer.WALK_SPEED: nobody is asked to sprint
const SPRINT := 5.8
const SEEN_HALF_ANGLE := 40.0       ## half of the narrowest view, over the shoulder while aiming
const BEHIND_EXTRA := 0.30
const MAX_SHOT_SPEED := 7.0
const FLOORS := {"melee": 0.60, "shot": 0.75, "lane": 0.70, "area": 0.70, "grab": 1.00, "room": 2.00}
const WIDE: Array[String] = ["lane", "area", "room"]
const PARTY_HP: Array[float] = [1.0, 1.6, 2.2]
const TURNS := 2                    ## windups at once for one wizard, and one more for each other

const ROWS := {
	"bad_sector_automaton": {"faction": 1, "rings": [3], "hp": 6, "patrol": 1.0, "chase": 2.2, "sight": 12.0,
		"poise": "heavy", "drag": 0.35, "cost": 4, "back": 0, "boss": false,
		"model": "models_v4_pack/enemies_hacker/enemy_sector_warden_v4",
		"attacks": [["Stuck Halberd", "area", 1.10, 22, 2.2, 0.0], ["Shoulder-Through", "lane", 1.00, 20, 1.1, 0.0]]},
	"bit_leech_crawler": {"faction": 1, "rings": [2, 3], "hp": 1, "patrol": 1.4, "chase": 3.6, "sight": 9.0,
		"poise": "light", "drag": 0.15, "cost": 1, "back": 0, "boss": false,
		"model": "models_v4_pack/enemies_hacker/enemy_bit_crawler_v4",
		"attacks": [["Latch", "grab", 1.00, 0, 0.0, 0.0]]},
	"cipher_shade": {"faction": 1, "rings": [2, 3], "hp": 3, "patrol": 1.4, "chase": 2.8, "sight": 11.0,
		"poise": "light", "drag": 0.15, "cost": 2, "back": 0, "boss": false,
		"model": "models_v4_pack/enemies_hacker/enemy_cipher_shade_v4",
		"attacks": [["Sealed Verse", "shot", 0.85, 14, 0.0, 6.0], ["Sash Snap", "melee", 0.70, 12, 0.0, 0.0]]},
	"syntax_gargoyle": {"faction": 1, "rings": [3], "hp": 4, "patrol": 0.0, "chase": 3.4, "sight": 14.0,
		"poise": "heavy", "drag": 0.35, "cost": 4, "back": 0, "boss": false,
		"model": "models_v4_pack/enemies_hacker/enemy_syntax_gargoyle_v4",
		"attacks": [["Closing Dive", "area", 1.40, 24, 2.4, 0.0]]},
	"checksum_pillar_mimic": {"faction": 1, "rings": [2, 3], "hp": 5, "patrol": 0.0, "chase": 0.0, "sight": 3.5,
		"poise": "anchored", "drag": 1.00, "cost": 3, "back": 0, "boss": false,
		"model": "models_v4_pack/enemies_hacker/enemy_checksum_mimic_v4",
		"attacks": [["Falling Total", "lane", 1.20, 26, 1.2, 0.0], ["Bite Down", "melee", 0.75, 16, 0.0, 0.0]]},
	"hex_hound": {"faction": 1, "rings": [3], "hp": 2, "patrol": 2.0, "chase": 5.0, "sight": 16.0,
		"poise": "light", "drag": 0.15, "cost": 3, "back": 0, "boss": false,
		"model": "models_v4_pack/enemies_hacker/enemy_hex_hound_v4",
		"attacks": [["Sixth-Bark Pounce", "lane", 0.80, 16, 0.8, 0.0]]},
	"glitch_wraith": {"faction": 1, "rings": [3], "hp": 4, "patrol": 1.6, "chase": 2.6, "sight": 13.0,
		"poise": "light", "drag": 0.15, "cost": 4, "back": 0, "boss": false,
		"model": "models_v4_pack/monsters_2/monster_glitch_wraith_v4",
		"attacks": [["Echo Step", "area", 1.00, 20, 1.6, 0.0]]},
	"hacker_avatar": {"faction": 1, "rings": [3], "hp": 6, "patrol": 0.0, "chase": 2.6, "sight": 40.0,
		"poise": "call", "drag": 0.55, "cost": 0, "back": 0, "boss": true,
		"model": "models_v4_pack/legendary_bosses/boss_hacker_avatar_v4",
		"attacks": [["Overwrite", "area", 1.50, 24, 3.0, 0.0], ["Hew", "lane", 1.10, 28, 1.4, 0.0], ["Interrupt", "shot", 0.90, 16, 0.0, 5.5], ["Turn the Page", "room", 3.00, 36, 6.0, 0.0], ["Escalate", "area", 1.40, 0, 2.0, 0.0]]},
	"goblin_scavenger": {"faction": 2, "rings": [1, 2], "hp": 1, "patrol": 1.1, "chase": 3.2, "sight": 7.5,
		"poise": "light", "drag": 0.15, "cost": 1, "back": 8, "boss": false,
		"model": "models_v2/goblin_scavenger_v2",
		"attacks": []},
	"goblin_thief": {"faction": 2, "rings": [1, 2], "hp": 1, "patrol": 2.6, "chase": 4.0, "sight": 13.0,
		"poise": "light", "drag": 0.15, "cost": 2, "back": 20, "boss": false,
		"model": "models_v2/goblin_thief_v2",
		"attacks": [["The Tug", "grab", 1.00, 0, 0.0, 0.0]]},
	"goblin_aggressive": {"faction": 2, "rings": [2], "hp": 2, "patrol": 0.0, "chase": 3.9, "sight": 11.5,
		"poise": "light", "drag": 0.15, "cost": 2, "back": 18, "boss": false,
		"model": "models_v2/goblin_aggressive_v2",
		"attacks": [["Cleaver Rush", "melee", 0.60, 14, 0.0, 0.0]]},
	"goblin_tinkerer": {"faction": 2, "rings": [2, 3], "hp": 2, "patrol": 1.1, "chase": 3.0, "sight": 10.0,
		"poise": "light", "drag": 0.15, "cost": 2, "back": 20, "boss": false,
		"model": "models_v4_pack/npcs_fauna/goblin_tinkerer_v4",
		"attacks": [["Rattle-Pot", "shot", 0.90, 8, 0.0, 6.0]]},
	"goblin_root_shaman": {"faction": 2, "rings": [2], "hp": 3, "patrol": 0.9, "chase": 2.4, "sight": 11.0,
		"poise": "light", "drag": 0.15, "cost": 3, "back": 0, "boss": false,
		"model": "models_v4_pack/enemies_goblins/enemy_goblin_shaman_v4",
		"attacks": [["Root Ring", "area", 1.30, 10, 2.6, 0.0]]},
	"goblin_alchemist_bomber": {"faction": 2, "rings": [2, 3], "hp": 2, "patrol": 1.3, "chase": 2.8, "sight": 12.0,
		"poise": "light", "drag": 0.15, "cost": 3, "back": 20, "boss": false,
		"model": "models_v4_pack/enemies_goblins/enemy_goblin_bomber_v4",
		"attacks": [["The Good One", "area", 1.30, 18, 2.4, 0.0]]},
	"goblin_scrap_brute": {"faction": 2, "rings": [2, 3], "hp": 6, "patrol": 1.0, "chase": 2.4, "sight": 11.0,
		"poise": "heavy", "drag": 0.35, "cost": 4, "back": 0, "boss": false,
		"model": "models_v4_pack/enemies_goblins/enemy_goblin_brute_v4",
		"attacks": [["Gatepost", "area", 1.20, 24, 2.4, 0.0], ["Barrel First", "lane", 1.00, 26, 1.2, 0.0]]},
	"goblin_snare_trapper": {"faction": 2, "rings": [1, 2], "hp": 2, "patrol": 1.2, "chase": 3.0, "sight": 12.0,
		"poise": "light", "drag": 0.15, "cost": 2, "back": 20, "boss": false,
		"model": "models_v4_pack/enemies_goblins/enemy_goblin_trapper_v4",
		"attacks": [["Jaw Trap", "area", 0.75, 6, 0.9, 0.0], ["Backhand Knife", "melee", 0.70, 12, 0.0, 0.0]]},
	"goblin_briar_rat_rider": {"faction": 2, "rings": [2, 3], "hp": 3, "patrol": 2.4, "chase": 5.2, "sight": 14.0,
		"poise": "light", "drag": 0.15, "cost": 3, "back": 0, "boss": false,
		"model": "models_v4_pack/enemies_goblins/enemy_goblin_rat_rider_v4",
		"attacks": [["Lantern Pass", "lane", 0.95, 18, 0.9, 0.0]]},
	"king_rattlebag": {"faction": 2, "rings": [2], "hp": 14, "patrol": 1.2, "chase": 3.2, "sight": 16.0,
		"poise": "heavy", "drag": 0.45, "cost": 0, "back": 0, "boss": true,
		"model": "models_v4_pack/enemies_goblins/enemy_goblin_king_v4",
		"attacks": [["Royal Bash", "melee", 0.80, 20, 0.0, 0.0], ["Sack Swing", "area", 1.40, 22, 3.0, 0.0], ["Flung Treasure", "shot", 0.90, 12, 0.0, 6.0], ["Taxes", "grab", 1.20, 0, 0.0, 0.0]]},
	"floppy_scrap_walker": {"faction": 2, "rings": [3], "hp": 36, "patrol": 1.6, "chase": 2.4, "sight": 30.0,
		"poise": "anchored", "drag": 0.55, "cost": 0, "back": 0, "boss": true,
		"model": "models_v4_pack/legendary_bosses/boss_goblin_scrap_walker_v4",
		"attacks": [["Mace Slam", "area", 1.45, 30, 3.0, 0.0], ["Stomp", "area", 1.25, 24, 2.6, 0.0], ["Shield Shove", "lane", 1.10, 22, 1.6, 0.0], ["Stew Volley", "shot", 0.90, 14, 0.0, 5.5], ["Royal Charge", "lane", 1.45, 36, 1.8, 0.0], ["Boil-Over", "room", 2.60, 32, 4.0, 0.0]]},
	"oracle_warden": {"faction": 3, "rings": [2], "hp": 3, "patrol": 1.1, "chase": 2.6, "sight": 16.0,
		"poise": "light", "drag": 0.15, "cost": 0, "back": 0, "boss": false,
		"model": "models_v2/oracle_warden_v2",
		"attacks": [["Halberd", "melee", 0.61, 22, 0.0, 0.0]]},
	"vault_inquisitor": {"faction": 3, "rings": [2], "hp": 5, "patrol": 1.1, "chase": 2.8, "sight": 16.0,
		"poise": "heavy", "drag": 0.35, "cost": 0, "back": 0, "boss": false,
		"model": "models_v4_pack/enemies_oracle_wilds/enemy_oracle_inquisitor_v4",
		"attacks": [["Glaive Sweep", "melee", 0.80, 24, 0.0, 0.0], ["Writ of Stillness", "area", 1.40, 0, 3.0, 0.0]]},
	"tome_golem": {"faction": 3, "rings": [2], "hp": 7, "patrol": 0.8, "chase": 2.0, "sight": 9.0,
		"poise": "heavy", "drag": 0.35, "cost": 0, "back": 0, "boss": false,
		"model": "models_v4_pack/enemies_oracle_wilds/enemy_library_sentinel_v4",
		"attacks": [["Closed Volume", "area", 1.25, 24, 2.4, 0.0], ["Loose Pages", "shot", 0.95, 10, 0.0, 5.5]]},
	"skeleton_sentinel": {"faction": 3, "rings": [2, 3], "hp": 2, "patrol": 1.5, "chase": 2.3, "sight": 10.0,
		"poise": "light", "drag": 0.15, "cost": 2, "back": 8, "boss": false,
		"model": "models_v4_pack/creatures_gear/skeleton_sentinel_v4",
		"attacks": [["Watchman's Swing", "melee", 0.60, 18, 0.0, 0.0]]},
	"voidglass_hollow_knight": {"faction": 3, "rings": [3], "hp": 8, "patrol": 1.2, "chase": 2.6, "sight": 12.0,
		"poise": "heavy", "drag": 0.35, "cost": 5, "back": 0, "boss": false,
		"model": "models_v4_pack/companions_units/enemy_voidglass_knight_v4",
		"attacks": [["Clean Cut", "melee", 0.95, 30, 0.0, 0.0], ["Hollow Lunge", "lane", 1.05, 26, 0.9, 0.0]]},
	"biting_grimoire": {"faction": 3, "rings": [2, 3], "hp": 2, "patrol": 0.0, "chase": 3.2, "sight": 2.6,
		"poise": "light", "drag": 0.15, "cost": 1, "back": 0, "boss": false,
		"model": "models_v4_pack/companions_units/enemy_grimoire_mimic_v4",
		"attacks": [["Snap Shut", "melee", 0.75, 14, 0.0, 0.0]]},
	"moonfall_crypt_lich": {"faction": 3, "rings": [3], "hp": 9, "patrol": 0.9, "chase": 1.8, "sight": 14.0,
		"poise": "heavy", "drag": 0.35, "cost": 6, "back": 0, "boss": false,
		"model": "models_v4_pack/enemies_oracle_wilds/enemy_moonfall_lich_v4",
		"attacks": [["Falling Moon", "area", 1.40, 22, 2.5, 0.0], ["Soul Verse", "shot", 0.90, 16, 0.0, 5.5]]},
	"astral_archon": {"faction": 3, "rings": [3], "hp": 40, "patrol": 0.0, "chase": 2.4, "sight": 30.0,
		"poise": "anchored", "drag": 0.55, "cost": 0, "back": 0, "boss": true,
		"model": "models_v4_pack/legendary_bosses/boss_astral_archon_v4",
		"attacks": [["Noon and Midnight", "melee", 0.95, 30, 0.0, 0.0], ["Crescent Cast", "lane", 1.15, 26, 1.2, 0.0], ["Orbit", "area", 1.60, 24, 3.0, 0.0], ["Named Star", "shot", 0.95, 16, 0.0, 6.0], ["Eclipse", "room", 3.00, 40, 6.0, 0.0]]},
	"briarwood_root_walker": {"faction": 4, "rings": [2], "hp": 6, "patrol": 0.8, "chase": 1.8, "sight": 8.0,
		"poise": "heavy", "drag": 1.00, "cost": 4, "back": 0, "boss": false,
		"model": "models_v4_pack/enemies_oracle_wilds/enemy_briar_treant_v4",
		"attacks": [["Root Sweep", "area", 1.15, 20, 2.3, 0.0], ["Reaching Root", "lane", 1.10, 16, 0.8, 0.0]]},
	"fen_lantern_stalker": {"faction": 4, "rings": [1, 2], "hp": 3, "patrol": 1.2, "chase": 3.0, "sight": 13.0,
		"poise": "light", "drag": 0.15, "cost": 2, "back": 0, "boss": false,
		"model": "models_v4_pack/enemies_oracle_wilds/enemy_fen_stalker_v4",
		"attacks": [["Bough Snatch", "lane", 0.90, 18, 0.8, 0.0]]},
	"ancient_moss_golem": {"faction": 4, "rings": [1, 2], "hp": 8, "patrol": 0.7, "chase": 1.7, "sight": 7.0,
		"poise": "anchored", "drag": 1.00, "cost": 0, "back": 0, "boss": false,
		"model": "models_v4_pack/monsters_2/monster_moss_golem_v4",
		"attacks": [["Two-Handed Pat", "area", 1.30, 20, 2.8, 0.0], ["Skipping Stone", "shot", 1.10, 14, 0.0, 6.0]]},
	"arcane_mimic_chest": {"faction": 4, "rings": [1, 2, 3], "hp": 4, "patrol": 0.0, "chase": 3.2, "sight": 2.6,
		"poise": "light", "drag": 0.15, "cost": 3, "back": 0, "boss": false,
		"model": "models_v4_pack/monsters_2/monster_mimic_chest_v4",
		"attacks": [["Lid", "melee", 0.80, 18, 0.0, 0.0], ["Hop and Clap", "area", 1.20, 18, 2.0, 0.0]]},
	"fen_slime_king": {"faction": 4, "rings": [1], "hp": 10, "patrol": 1.0, "chase": 2.0, "sight": 8.0,
		"poise": "heavy", "drag": 0.35, "cost": 5, "back": 0, "boss": false,
		"model": "models_v4_pack/monsters_2/monster_fen_slime_king_v4",
		"attacks": [["Royal Visit", "area", 1.25, 20, 2.6, 0.0], ["Damp Regards", "shot", 0.90, 8, 0.0, 4.5]]},
	"amethyst_basilisk": {"faction": 4, "rings": [3], "hp": 7, "patrol": 1.3, "chase": 2.8, "sight": 10.0,
		"poise": "heavy", "drag": 0.35, "cost": 5, "back": 0, "boss": false,
		"model": "models_v4_pack/enemies_oracle_wilds/enemy_crystal_basilisk_v4",
		"attacks": [["The Long Look", "area", 1.55, 24, 2.8, 0.0], ["Tail", "melee", 0.75, 16, 0.0, 0.0]]},
	"amethyst_wyrm": {"faction": 4, "rings": [3], "hp": 44, "patrol": 0.0, "chase": 3.0, "sight": 40.0,
		"poise": "anchored", "drag": 0.55, "cost": 0, "back": 0, "boss": true,
		"model": "models_v4_pack/legendary_bosses/boss_amethyst_wyrm_v4",
		"attacks": [["Breach", "area", 1.75, 32, 3.4, 0.0], ["Crystal Rain", "area", 1.20, 14, 1.8, 0.0], ["Shard Breath", "area", 1.65, 26, 3.5, 0.0], ["Tail Furrow", "lane", 1.15, 24, 1.6, 0.0], ["Closing Coil", "room", 2.80, 38, 4.0, 0.0]]},
	"elder_fen_bog_titan": {"faction": 4, "rings": [3], "hp": 40, "patrol": 0.6, "chase": 1.6, "sight": 24.0,
		"poise": "anchored", "drag": 0.55, "cost": 0, "back": 0, "boss": true,
		"model": "models_v4_pack/legendary_bosses/boss_fen_bog_titan_v4",
		"attacks": [["Shell Drop", "area", 1.60, 30, 3.4, 0.0], ["Head Ram", "lane", 1.35, 28, 1.6, 0.0], ["Willow Lash", "melee", 0.95, 20, 0.0, 0.0], ["Spore Lamps", "shot", 0.95, 10, 0.0, 4.5], ["Reed Tide", "room", 2.60, 24, 3.5, 0.0]]},
}


## The least time an attack of this kind may warn for.
static func least_warning(kind: String, metres_to_safety: float) -> float:
	var least: float = FLOORS[kind]
	return maxf(least, REACTION + metres_to_safety / WALK) if kind in WIDE else least


## How long this one warns for. Fix it as the windup begins. It asks where the wizard faces and
## never where the camera looks, so every view gets the same fight.
static func warning_for(attack: Array, attacker: Vector3, wizard: Vector3, facing: Vector3) -> float:
	var way := Vector2(attacker.x - wizard.x, attacker.z - wizard.z)
	var ahead := Vector2(facing.x, facing.z)
	var is_behind := way.length() > 0.01 and ahead.length() > 0.01 \
		and absf(ahead.angle_to(way)) > deg_to_rad(SEEN_HALF_ANGLE)
	return attack[2] + (BEHIND_EXTRA if is_behind else 0.0)


static func hp_for(id: String, wizards: int) -> int:
	var row: Dictionary = ROWS[id]
	# The Avatar counts broken calls, not wounds, so company does not change it.
	if not row.boss or row.poise == "call":
		return row.hp
	return ceili(row.hp * PARTY_HP[clampi(wizards, 1, 3) - 1])


## Whether another windup may begin. `kinds` are those under way, `slowed` whether the wizard is.
static func may_wind_up(kind: String, kinds: Array[String], wizards := 1, slowed := false) -> bool:
	if kinds.size() >= TURNS + wizards - 1:
		return false
	if kind not in WIDE:
		return true
	return not slowed and not kinds.any(func(other: String) -> bool: return other in WIDE)


## Everything in the table that breaks a rule. A test should want this empty.
static func find_unfair() -> Array[String]:
	var unfair: Array[String] = []
	for id: String in ROWS:
		var row: Dictionary = ROWS[id]
		if row.chase > SPRINT:
			unfair.append("%s outruns a sprint" % id)
		for attack: Array in row.attacks:
			if attack[2] + 0.001 < least_warning(attack[1], attack[4]):
				unfair.append("%s: %s warns too late" % [id, attack[0]])
			if attack[5] > MAX_SHOT_SPEED:
				unfair.append("%s: %s flies too fast" % [id, attack[0]])
	return unfair
```

### What it plugs into

| Need | Where |
|---|---|
| A bolt, snare, Nova or thrust lands | `check_bolt_hit()`, `apply_snare()`, `apply_nova()`, `apply_melee_hit()`: same names, same answers |
| A blow lands on the wizard | `on_player_hit_fn(damage, from_pos)` |
| Sounds | `on_sound_fn(event, kind, pos)` |
| **New:** the HUD edge marker | `on_threat_fn(source_id, kind, pos, seconds)` as each windup begins, and again with 0 s if it is broken |
| **New:** drops | `on_drop_fn(items, pos)` |
| **New:** the Writ of Stillness | one more reason, `sealed`, from `CozySpells.find_blink()`, asked before mana is spent |

### Tests worth having

1. `find_unfair()` is empty.
2. Every attack, dodged by walking only, from the worst starting spot, does no damage.
3. The same fight on the same seed gives the same result in all three views.
4. With sound off, and again with the picture off, a tester can name the direction of every attack.
5. No fight can start more than two windups, or two wide ones, in the same moment.
6. Each boss can be finished from a full bar with only what grows in its arena, no focus and no potions.
7. The Safe Pocket is untouched by the Thief, the King and the Slime King.

---

## 11. Build notes

### Found in the present build

Read from the code, not play-tested.

1. **The thief's tug has no HUD warning.** The design spec asks for an urgent directional marker. `cozy_creatures.gd` raises `thief_tug`, but `_on_creature_alert()` in `cozy_main.gd` has no case for it. In first person only the sound and the shaking pack give it away. **Fix this first:** rule 5 depends on the same marker.
2. **Two shipped telegraphs are under the 0.60 s floor.** On this document's clock the Skeleton gives 0.50 s (0.30 windup, 0.20 swing) and the Raider 0.44 s (0.32 and 0.12). The cards above use 0.60. To get there, set the Skeleton's `TELEGRAPH_TIME` to 0.40 and the Raider's to 0.48. `verify_cozy_art_hud.gd` expects exactly 300 ms from the Skeleton and will need the new number.
3. **Aether Surge does not pierce.** `MAGIC_SYSTEM_DEBRIEF.md` calls it piercing. In code it stops at the first thing it hits. This document follows the code.

### Suggested order

| Step | Build | Why |
|:---:|---|---|
| 1 | HUD edge marker, the two telegraph changes, drops | Everything else stands on them |
| 2 | Bit-Leech, Tinkerer, Mimic Chest, Fen Slime King | One each of swarm, turret, disguise and elite. All four models are done |
| 3 | Hex Hound, Scrap-Brute, Glitch Wraith, Lantern-Stalker, Moss Golem | Opens Rings 2 and 3 |
| 4 | **King Rattlebag** | The smallest boss, and the one with the most character |
| 5 | The remaining creatures, region by region | |
| 6 | The other five bosses, the Avatar last | It needs Volume 1's third act round it |

**If time runs short, cut in this order:** Cipher Shade, Biting Grimoire, Snare-Trapper, Vault Inquisitor, Voidglass Hollow Knight. No quest or story beat needs them.

### For the lead to decide

1. **Where is Sector-Zero?** Volume 1 puts the Monolith and its rift at Moonfall Ruins. Volume 3 says it was under the Compass Hearth all along. The map draws a Sector-Zero Monolith at `(622, -612)`. The Avatar's arena uses the map. It moves easily.
2. **How tall is he?** Volume 1 says wizard-sized, never towering. The Avatar model is 3.2 m. Section 3.8 treats the model as something he wears.
3. **Goblin names.** The brief says *Aggressive Goblin*. Volumes 2 to 4 say *Raider*. The id here is `goblin_aggressive`, to match the live archetype, and players should see *Raider*.
4. **Scale.** `CLAUDE.md` still asks for three to five enemy types and a build that fits a floppy disk. This bestiary follows `GAME_DESIGN_SPEC.md` and the 1,600 m plan, which are far past both.
