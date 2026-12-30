# 04: Voice Barks & Item Flavor

> 138 voice lines and 60 tooltips. Tone: cozy dark-fantasy folklore, with the 1.44 MB partition showing only at the seams.

**Contents:** [House rules](#house-rules) · [Casting](#casting) · [Three Wizards](#1-the-three-wizards-54) · [Hacker Man](#2-the-hacker-man-18) · [Artisans](#3-sanctuary-artisans-18) · [Wardens & Archivist](#4-oracle-wardens--archivist-24) · [Goblins](#5-goblin-hollow-24) · [Tooltips](#6-item-tooltips-60) · [Open questions](#open-questions)

---

## House rules

- **Who may say what.** Only the Hacker Man says *sector*, *partition* or *write-protect* aloud. Everyone else sees the same thing and describes it as moss, stars, stitching or luck.
- **Canon numbers.** 1,474,560 marks (the library plaque), 2,880 sectors, 80 rings, 18 sectors to a ring, two sides.
- **Tooltips are flavor, not rules.** Keep stats and effects in their own UI line.

**Voice lines.** The ID is the manifest `id` and the file stem. The manifest `text` is Delivery, a space, then Line. Subtitles show Line only.

```json
{
  "id": "voice_scholar_siphon_1",
  "label": "Scholar: Siphon 1",
  "speaker": "Arcane Scholar",
  "voice_id": "<cast first>",
  "model_id": "eleven_v3",
  "bus": "SFX",
  "base_db": -8,
  "text": "[hushed, precise] Slowly. It sings flat when you rush it.",
  "file_rel": "generated/voice_scholar_siphon_1.mp3"
}
```

## Casting

| Speaker | Voice | `voice_id` |
|---|---|---|
| Arcane Scholar | Dry, exact, quietly delighted by danger. Takes notes mid-crisis. | To cast |
| Emerald Herbalist | Warm, earthy, unhurried. Talks to plants, stones and thieves alike. | To cast |
| Crimson Astromancer | Grand, proud, a little theatrical. Bad at whispering. | To cast |
| The Hacker Man | Calm old scholar with a slight machine cadence. Never loud, never gloating. | `pqHfZKP75CvOlQylNhV4` (in manifest) |
| Quartermaster Tailor | Fussy, fond, pins between the teeth. | To cast |
| Alchemist Elder | Gravelly, blunt, kind underneath. | To cast |
| Oracle Wardens | Level and courteous. The courtesy is the warning. | To cast |
| The Archivist | Papery, distracted, sharp when a book is at risk. | To cast |
| Goblin clans | Raspy, giggling, breathless. | `N2lVS1w4EtoT3dr4eOWO` (in manifest) |
| King Rattlebag | A big voice in a small tunnel. Total confidence, no grounds. | To cast |

---

## 1. The Three Wizards (54)

### Crystal siphon

| ID | Line | Delivery |
|---|---|---|
| `voice_scholar_siphon_1` | Slowly. It sings flat when you rush it. | `[hushed, precise]` |
| `voice_scholar_siphon_2` | Note the pitch. It always stops on eight. | `[murmuring, curious]` |
| `voice_scholar_siphon_3` | One more facet. Then I put the quill down. I promise. | `[quiet, dry]` |
| `voice_herbalist_siphon_1` | Easy now, little light. Into the jar with you. | `[soft, soothing]` |
| `voice_herbalist_siphon_2` | Thank you, stone. I'll leave the roots alone. | `[warm, quiet]` |
| `voice_herbalist_siphon_3` | Something under here is drinking too. | `[whispers, uneasy]` |
| `voice_astromancer_siphon_1` | Come down, spark. The sky can spare you. | `[hushed, grand]` |
| `voice_astromancer_siphon_2` | Burn for me. Just a little. Just enough. | `[low, coaxing]` |
| `voice_astromancer_siphon_3` | This one fell from a star I know. | `[quiet, wistful]` |

### Safe Pocket save

| ID | Line | Delivery |
|---|---|---|
| `voice_scholar_pocket_1` | Filed where no hand can reach it. | `[satisfied, quiet]` |
| `voice_scholar_pocket_2` | If I fall, this page survives me. | `[calm, matter-of-fact]` |
| `voice_scholar_pocket_3` | Tucked, tied, and catalogued. | `[brisk, pleased]` |
| `voice_herbalist_pocket_1` | In you go. Right beside my heart. | `[tender]` |
| `voice_herbalist_pocket_2` | Snug as a seed in winter. | `[warm, smiling]` |
| `voice_herbalist_pocket_3` | Whatever happens to me, you get home. | `[soft, serious]` |
| `voice_astromancer_pocket_1` | Mine. Even death has to ask for it. | `[proud, low]` |
| `voice_astromancer_pocket_2` | Sealed. Let them rob the rest. | `[smug]` |
| `voice_astromancer_pocket_3` | One treasure the night can't have. | `[hushed, triumphant]` |

### Goblin chase

| ID | Line | Delivery |
|---|---|---|
| `voice_scholar_chase_1` | Stop! That is a library copy! | `[shouting, indignant]` |
| `voice_scholar_chase_2` | It went left. They always go left. | `[out of breath, analytical]` |
| `voice_scholar_chase_3` | Fascinating gait. Give it back! | `[panting, curious then sharp]` |
| `voice_herbalist_chase_1` | Oi! Those aren't even ripe! | `[shouting, exasperated]` |
| `voice_herbalist_chase_2` | Come back here, you muddy little turnip! | `[shouting, half laughing]` |
| `voice_herbalist_chase_3` | I'd have shared, you know! I'd have shared! | `[calling out, hurt]` |
| `voice_astromancer_chase_1` | Run, goblin. Starlight is faster. | `[cold, amused]` |
| `voice_astromancer_chase_2` | That was mine, you thieving little eclipse! | `[shouting, outraged]` |
| `voice_astromancer_chase_3` | Twelve breaths to the burrow. I need six. | `[running, confident]` |

### Waystone extract

| ID | Line | Delivery |
|---|---|---|
| `voice_scholar_extract_1` | The stone is reading us. Hold still. | `[hushed, intent]` |
| `voice_scholar_extract_2` | Five breaths. Don't lose your place. | `[steady, tense]` |
| `voice_scholar_extract_3` | Home, please. And spell it correctly. | `[polite, strained]` |
| `voice_herbalist_extract_1` | Smell that? Hearth smoke. Nearly there. | `[relieved, warm]` |
| `voice_herbalist_extract_2` | Hold on to me, and mind the baskets. | `[reassuring, quick]` |
| `voice_herbalist_extract_3` | Goodnight, valley. Keep the rest for tomorrow. | `[soft, fond]` |
| `voice_astromancer_extract_1` | Open, old stone. I have places to gloat. | `[grand, impatient]` |
| `voice_astromancer_extract_2` | Let them come. The light is nearly ours. | `[defiant, low]` |
| `voice_astromancer_extract_3` | Look up. That one's our way home. | `[quiet awe]` |

### Vault stealth

| ID | Line | Delivery |
|---|---|---|
| `voice_scholar_vault_1` | Soft feet. Touch nothing twice. | `[whispers, precise]` |
| `voice_scholar_vault_2` | That shelf casts no shadow. Behind it, quickly. | `[whispers, excited]` |
| `voice_scholar_vault_3` | Fourteen paces. The Warden sees no farther. | `[whispers, calculating]` |
| `voice_herbalist_vault_1` | Shh. Even the candles are listening. | `[whispers, nervous]` |
| `voice_herbalist_vault_2` | Moss walks quieter than I do. | `[whispers, rueful]` |
| `voice_herbalist_vault_3` | I only want a look. My hands want more. | `[whispers, guilty]` |
| `voice_astromancer_vault_1` | I was not made for whispering. | `[loud whisper, irritated]` |
| `voice_astromancer_vault_2` | Everything past that rope is glittering at me. | `[whispers, tempted]` |
| `voice_astromancer_vault_3` | One warden, one shadow. I'll take the shadow. | `[whispers, cocky]` |

### Finding an ASCII seam

| ID | Line | Delivery |
|---|---|---|
| `voice_scholar_seam_1` | There are letters under the stone. Small ones. | `[hushed, amazed]` |
| `voice_scholar_seam_2` | This crack isn't broken. It's written. | `[slow, realizing]` |
| `voice_scholar_seam_3` | I've read this wall before. It was a tree. | `[quiet, unsettled]` |
| `voice_herbalist_seam_1` | The bark's gone square here. Poor thing. | `[soft, concerned]` |
| `voice_herbalist_seam_2` | Nothing grows along this line. Nothing dies, either. | `[quiet, wary]` |
| `voice_herbalist_seam_3` | It's warm. There's a hum behind the moss. | `[whispers, listening]` |
| `voice_astromancer_seam_1` | There's a night sky in this crack. Not ours. | `[hushed, shaken]` |
| `voice_astromancer_seam_2` | Those aren't stars. Stars don't stand in rows. | `[slow, uneasy]` |
| `voice_astromancer_seam_3` | It blinked. Tell me you saw it blink. | `[whispers, urgent]` |

---

## 2. The Hacker Man (18)

Eighteen whispers, one for each sector of a single ring. Any order works, but save `18` for last: it closes the ring and sends the player back to `01`.

| ID | Best trigger | Line | Delivery |
|---|---|---|---|
| `voice_hacker_sector_01` | First seam of a raid | Sector one. This is where the valley learned to say its own name. | `[calm, eerie, hushed]` |
| `voice_hacker_sector_02` | Entering a raid | I knocked at every door on this ring. Yours was the one left open. | `[quiet, dry amusement]` |
| `voice_hacker_sector_03` | Night sky, open ground | You call it the moon. I remember it as the hub we all turned around. | `[soft, nostalgic]` |
| `voice_hacker_sector_04` | New region | Eighty rings in the world, little spark. You have walked so few. | `[gentle, distant]` |
| `voice_hacker_sector_05` | Near water | The river skips here. Listen. There. The same ripple, twice. | `[whispers, attentive]` |
| `voice_hacker_sector_06` | Sealed door or ward | Write-protect. They slid one small tab, and called it a blessing. | `[calm, faintly bitter]` |
| `voice_hacker_sector_07` | Wind, idle | Somewhere a shutter slides open, and you feel it as the wind. | `[whispers, slow]` |
| `voice_hacker_sector_08` | Spell fizzles | I did not break your spell. I read it to the end. | `[calm, precise]` |
| `voice_hacker_sector_09` | Moonfall Ruins | There was a village in this sector. I kept its name. It would not fit anywhere else. | `[quiet, grieving]` |
| `voice_hacker_sector_10` | Low health | Memory does not burn, wizard. It flakes. A little rust on the finger, and a summer is gone. | `[soft, sorrowful]` |
| `voice_hacker_sector_11` | Voidglass drained | Do not pity the bad sectors. They are the only places no one reads us. | `[whispers, intimate]` |
| `voice_hacker_sector_12` | Goblin Hollow | The goblins are right to kneel to the square. They have merely chosen the wrong side. | `[dry amusement, unhurried]` |
| `voice_hacker_sector_13` | Astral Heart drained | For every star I add, something must make room. Tonight, it was a birdsong. | `[calm, regretful]` |
| `voice_hacker_sector_14` | Castle interior | Two thousand, eight hundred and eighty rooms, and someone always leaves a candle burning. | `[musing, hushed]` |
| `voice_hacker_sector_15` | Oracle Sanctum | Ask your Oracles who wrote the first line. Listen for which one stops breathing. | `[whispers, conspiratorial]` |
| `voice_hacker_sector_16` | Standing at a seam | The partition is thin tonight. Put your palm to it. I already have. | `[whispers, very close]` |
| `voice_hacker_sector_17` | Waystone extraction | You carry your treasure home. I am trying to carry the home. | `[tired, sincere]` |
| `voice_hacker_sector_18` | All others heard | Eighteen whispers make a ring. Now turn, little spark, and read me from the start. | `[calm, eerie, almost kind]` |

---

## 3. Sanctuary Artisans (18)

### Quartermaster Tailor

| ID | Trigger | Line | Delivery |
|---|---|---|---|
| `voice_tailor_greet_1` | Approach stall | Ah, there you are. Stand still. Those straps are a disgrace. | `[fussy, affectionate]` |
| `voice_tailor_greet_2` | Approach stall | Coin on the counter, mud on the mat. | `[brisk, cheerful]` |
| `voice_tailor_greet_3` | Approach stall | Two buttons missing. What chased you? | `[peering, concerned]` |
| `voice_tailor_upgrade_1` | Pack upgraded | There. Room for more trouble, double-stitched. | `[proud]` |
| `voice_tailor_upgrade_2` | Pack upgraded | The inner pocket is soul-thread. Even I can't pick it. | `[confiding]` |
| `voice_tailor_upgrade_3` | Pack upgraded | Wear it a week before you swear at it. | `[dry]` |
| `voice_tailor_sell_1` | Item sold | I'll take it. Turn it to face the wall, would you? | `[uneasy, polite]` |
| `voice_tailor_sell_2` | Item sold | Fair price. Don't tell the goblins what I paid. | `[lowered voice, amused]` |
| `voice_tailor_defeat_1` | Return after defeat | Satchel gone, wizard back. I've seen worse trades. | `[gentle, relieved]` |

### Alchemist Elder

| ID | Trigger | Line | Delivery |
|---|---|---|---|
| `voice_alchemist_greet_1` | Approach cauldron | Wipe your boots. The cauldron notices. | `[gravelly, deadpan]` |
| `voice_alchemist_greet_2` | Approach cauldron | Sit, sit. You smell of fen and bad decisions. | `[gruff, fond]` |
| `voice_alchemist_greet_3` | Approach cauldron | Show me your basket. No, the one you're hiding. | `[knowing]` |
| `voice_alchemist_brew_1` | Brew started | Stir left. Right is for poisons. | `[muttering, focused]` |
| `voice_alchemist_brew_2` | Brew done | Hear it purr? Now it's medicine. | `[pleased, quiet]` |
| `voice_alchemist_brew_3` | Brew done | Three drops. Four, and you'll remember someone else's childhood. | `[warning, casual]` |
| `voice_alchemist_hurt_1` | Low health in Sanctuary | Drink. Complain after. | `[blunt, kind]` |
| `voice_alchemist_lore_1` | Idle | My gran's recipe. Hers stopped mid-word, so mine does too. | `[musing]` |
| `voice_alchemist_lore_2` | Idle | Mushrooms are coming up in neat rows lately. I don't care for it. | `[low, troubled]` |

---

## 4. Oracle Wardens & Archivist (24)

### Vigilant Wardens

| ID | Trigger | Line | Delivery |
|---|---|---|---|
| `voice_warden_patrol_1` | Patrol | Halberd high, lantern low. All's well. | `[steady, routine]` |
| `voice_warden_patrol_2` | Patrol | Second bell, and the books are quiet. | `[calm, tired]` |
| `voice_warden_patrol_3` | Patrol | I've walked this hall so long, it walks back. | `[muttering, wry]` |
| `voice_warden_patrol_4` | Patrol | Third stair creaks. It didn't yesterday. | `[low, wary]` |
| `voice_warden_suspicion_1` | Suspicion | Who's there? Step where the candles can see you. | `[firm, alert]` |
| `voice_warden_suspicion_2` | Suspicion | Traveler. Your hands, please. Slowly. | `[courteous, cold]` |
| `voice_warden_suspicion_3` | Near the vault rope | That rope is not decoration. | `[flat, warning]` |
| `voice_warden_suspicion_4` | Disturbed seal | Strange. That seal was facing the other way. | `[quiet, suspicious]` |
| `voice_warden_wanted_1` | Theft witnessed | Thief in the vault! Bar the postern! | `[shouting, commanding]` |
| `voice_warden_wanted_2` | Wanted wizard seen | That's the face on the notice! Take them! | `[shouting, urgent]` |
| `voice_warden_wanted_3` | Wanted wizard seen | Ring the bell! The Wanted one walks! | `[shouting, alarmed]` |
| `voice_warden_wanted_4` | Chase | Put it back, and you may leave on your feet. | `[stern, controlled]` |
| `voice_warden_trusted_1` | Trusted greeting | Friend of the Oracles. Pass, and mind the ladders. | `[warm, formal]` |
| `voice_warden_trusted_2` | Trusted at the vault | For you, the rope is only a rope. | `[quiet, smiling]` |
| `voice_warden_trusted_3` | Trusted greeting | Good evening, trusted one. The orb asked after you. | `[polite, slightly awed]` |
| `voice_warden_trusted_4` | Trusted at the vault | The vault stands open. So do we, tonight. | `[calm, welcoming]` |

### The Archivist

| ID | Trigger | Line | Delivery |
|---|---|---|---|
| `voice_archivist_patrol_1` | Idle | Shelf nine. Shelf ten. Shelf ten. Hm. | `[murmuring, puzzled]` |
| `voice_archivist_patrol_2` | Idle | Three thousand books, and one of them is reading back. | `[papery, thoughtful]` |
| `voice_archivist_suspicion_1` | Near a restricted book | That volume is chained for your comfort, not its own. | `[prim, warning]` |
| `voice_archivist_suspicion_2` | Near the hidden vault | You're standing very close to a shelf that isn't there. | `[soft, pointed]` |
| `voice_archivist_wanted_1` | Book stolen | Overdue! Overdue, and stolen besides! | `[shrill, scandalized]` |
| `voice_archivist_wanted_2` | Book stolen | Wardens! Someone is leaving with the margins! | `[shouting, horrified]` |
| `voice_archivist_trusted_1` | Trusted greeting | Ah, you return things. Sit anywhere. | `[delighted, quiet]` |
| `voice_archivist_trusted_2` | Trusted greeting | For you, the full index. Don't read page zero aloud. | `[confiding, amused]` |

---

## 5. Goblin Hollow (24)

### The clans

| ID | Clan | Trigger | Line | Delivery |
|---|---|---|---|---|
| `voice_goblin_theft_1` | Thief | Item stolen | Lighter now, wizard? You're welcome! | `[giggles, taunting]` |
| `voice_goblin_theft_2` | Thief | Item stolen | Snip-snap, strap goes slack! | `[singsong, raspy]` |
| `voice_goblin_theft_3` | Thief | Rare item stolen | Got the glowy! Got the glowy! | `[ecstatic, breathless]` |
| `voice_goblin_theft_4` | Scavenger | Loot found | Finders! Finders! Not saying the other bit! | `[cackling]` |
| `voice_goblin_theft_5` | Raider | Wizard robbed or beaten | Your pocket said yes! | `[gruff, gleeful]` |
| `voice_goblin_burrow_1` | Thief | Fleeing | Down, down, down! Mind the king's spoons! | `[panicked, giggling]` |
| `voice_goblin_burrow_2` | Raider | Fleeing | Pull the root! Pull the root behind you! | `[shouting, urgent]` |
| `voice_goblin_burrow_3` | Thief | Reached burrow | Too tall, wizard! Dig or cry! | `[muffled, mocking]` |
| `voice_goblin_burrow_4` | Scavenger | Loot stashed | Stash it, sniff it, sit on it! | `[chanting, pleased]` |
| `voice_goblin_burrow_5` | Scavenger | Hiding | Shh. Be a stump. Be a stump. | `[whispers, terrified]` |
| `voice_goblin_worship_1` | Raider | Near a floppy relic | Square shiny! Hats off! Hats OFF! | `[awed, then bellowing]` |
| `voice_goblin_worship_2` | Thief | Near a floppy relic | It slides! Click. It slides back! Click. | `[entranced, giggling]` |
| `voice_goblin_worship_3` | Scavenger | At the shrine | The Great Flat One shuts its little door. We are blessed. | `[solemn, raspy]` |
| `voice_goblin_worship_4` | Scavenger | At the shrine | One corner's snipped. That's where the luck gets in. | `[hushed, expert]` |
| `voice_goblin_worship_5` | Thief | At the shrine | Don't lick it, Nib. Last time it forgot your name. | `[whispers, scolding]` |

### King Rattlebag

| ID | Trigger | Line | Delivery |
|---|---|---|---|
| `voice_rattlebag_theft_1` | Theft nearby | Who robs the robber? Nobody! Write that down! | `[booming, delighted]` |
| `voice_rattlebag_theft_2` | Loot delivered | Bring it here! Slower! Make it an entrance! | `[commanding, theatrical]` |
| `voice_rattlebag_theft_3` | Loot delivered | A wizard's satchel! The finest of chairs! | `[rapturous]` |
| `voice_rattlebag_burrow_1` | Retreat | Fall back! Kings go first, it's tradition! | `[shouting, hurried]` |
| `voice_rattlebag_burrow_2` | Burrow breached | Seal the hollow! Count the spoons! Count them again! | `[panicked, imperious]` |
| `voice_rattlebag_burrow_3` | Hiding | I'm not hiding. I am reigning, quietly, in a hole. | `[muffled, dignified]` |
| `voice_rattlebag_worship_1` | At the shrine | Kneel, my rattlers. The Square is thinking. | `[hushed, grand]` |
| `voice_rattlebag_worship_2` | At the shrine | One day it'll open its shutter, and we'll all be inside. | `[dreamy, reverent]` |
| `voice_rattlebag_worship_3` | Alone at the shrine | It whispers numbers at night. I say goodnight back. | `[soft, unexpectedly tender]` |

---

## 6. Item Tooltips (60)

The block is a valid GDScript constant. Look items up by key: `ITEM_FLAVOR[item_id].tooltip`.

| `source` | Meaning | Count |
|---|---|---:|
| `icon` | The key is an icon file in `assets/icons_v4/` | 20 |
| `model` | The key is a model file in `assets/models_v4_pack/` | 8 |
| `live` | Already in the game without a description. The key number is the tier in `CozyEconomy.SATCHELS` or `CozyProgression.STAFF_FOCUSES` | 7 |
| `new` | Proposed here, with no art or item data yet | 25 |

Potions already in `cozy_economy.gd` have descriptions and keep them, so every potion below is a new one.

```gdscript
const ITEM_FLAVOR := {
	# Backpacks (9)
	"pack_apprentice_satchel": {"name": "Apprentice's Moon Satchel", "source": "icon",
		"tooltip": "First satchel, first scroll, first lost lunch. The blue patch covers something square."},
	"pack_herbalist_wicker": {"name": "Herbalist's Wicker", "source": "icon",
		"tooltip": "Woven fen-willow, always a little damp. Shut it overnight and the mushrooms rearrange themselves."},
	"pack_alchemist_vialpack": {"name": "Alchemist's Vialpack", "source": "icon",
		"tooltip": "Three vials, one still-pipe, no sudden movements. It gurgles when it disagrees with you."},
	"pack_oracle_reliquary": {"name": "Oracle's Reliquary Pack", "source": "icon",
		"tooltip": "A shrine with shoulder straps. Open both wings at once and the eye inside finishes its thought."},
	"pack_sector_zero_techpack": {"name": "Sector-Zero Techpack", "source": "icon",
		"tooltip": "No tailor claims the stitching. The dial turns by itself, clicks once, and seems satisfied."},
	"satchel_tier_0": {"name": "Patched Burlap Herb-Pouch", "source": "live",
		"tooltip": "More patch than pouch. It has carried nine wizards' suppers, and one wizard out of a bog."},
	"satchel_tier_1": {"name": "Weathered Leather Messenger Satchel", "source": "live",
		"tooltip": "Rain-stiff leather, made for letters. One still turns up now and then, addressed to you."},
	"satchel_tier_2": {"name": "Buckled Archivist's Scroll-Satchel", "source": "live",
		"tooltip": "Every buckle is numbered. Scrolls come out in the order they went in, whether you like it or not."},
	"satchel_tier_3": {"name": "Runed Reliquary Field Pack", "source": "live",
		"tooltip": "Its runes warm when something precious is near. They have never once warmed for gold."},

	# Outfits and hats (9)
	"outfit_starlight_mantle": {"name": "Starlight Mantle", "source": "icon",
		"tooltip": "Cut from a single night and hemmed before dawn. Count its stars tomorrow: one will have moved."},
	"outfit_fen_herbalist_poncho": {"name": "Fen Herbalist's Poncho", "source": "icon",
		"tooltip": "Moss-dyed, toadstool-pinned, dry to the knee. Frogs consider it a formal invitation."},
	"outfit_oracle_crimson_robe": {"name": "Oracle's Crimson Robe", "source": "icon",
		"tooltip": "Worn by those who read the orb. The key at the belt fits no lock in the Bastion."},
	"outfit_hacker_circuit_cloak": {"name": "Circuit Cloak", "source": "icon",
		"tooltip": "The hem comes away in tidy little squares. They are never found on the floor."},
	"cosmetic_crescent_wizard_hat": {"name": "Crescent Wizard Hat", "source": "icon",
		"tooltip": "Bent by weather, opinion and one low doorway. The star on the tip points home, eventually."},
	"wizard_hat_relic_v4": {"name": "Hat of the First Academy", "source": "model",
		"tooltip": "Centuries old and still warm inside. Whoever left it meant to come right back."},
	"outfit_scholar_indigo_robe": {"name": "Scholar's Indigo Robe", "source": "new",
		"tooltip": "Ink to the elbows, crumbs to the hem. The left sleeve is an index to the right."},
	"outfit_warden_tabard": {"name": "Off-Duty Warden's Tabard", "source": "new",
		"tooltip": "A gold astrolabe, stitched by hand. Inside the collar, much smaller: IF FOUND, RETURN TO POST."},
	"cosmetic_spoon_crown": {"name": "Spoon Crown", "source": "new",
		"tooltip": "Eleven spoons and a ladle, hammered round. Goblins bow to it. Cooks weep."},

	# Staves, focuses and shield (9)
	"staff_herbalist_root": {"name": "Living Root Staff", "source": "icon",
		"tooltip": "Still growing. Lean on it too long in one spot and you will need a spade to leave."},
	"staff_oracle_crescent": {"name": "Oracle's Crescent", "source": "icon",
		"tooltip": "The eye in the moon watches the reader, not the page. It winces at spelling mistakes."},
	"staff_hacker_sector": {"name": "Sector Staff", "source": "icon",
		"tooltip": "A wheel cut into even slices, one of them torn loose. It hums, seeks, and finds you."},
	"wizard_staff_aetherite_v4": {"name": "Aetherite Staff", "source": "model",
		"tooltip": "One blue crystal, and an old hand's grip worn into the wood. It fits yours exactly."},
	"staff_focus_1": {"name": "Aetherite Prism", "source": "live",
		"tooltip": "Drinks from a crystal without spilling. Hold it near a candle and the flame leans in."},
	"staff_focus_2": {"name": "Voidglass Conduit", "source": "live",
		"tooltip": "Spells go in loud and come out thin, quick and slightly sorry."},
	"staff_focus_3": {"name": "Astral Heart Core", "source": "live",
		"tooltip": "It beats once a second beside your own heart. After a week, yours keeps better time."},
	"shield_aegis_buckler": {"name": "Aegis Buckler", "source": "icon",
		"tooltip": "Its star points at whatever is about to hit you. The dent is from the one time it was wrong."},
	"staff_goblin_ladle": {"name": "Goblin Ladle-Staff", "source": "new",
		"tooltip": "Officially a spoon. It has won four duels and ruined one soup."},

	# Potions (9)
	"potion_hearthwarmer": {"name": "Hearthwarmer Cordial", "source": "new",
		"tooltip": "Cinnamon, ember ash, a spoon of lamplight. You will smell home from two valleys off."},
	"potion_hushfoot": {"name": "Hushfoot Oil", "source": "new",
		"tooltip": "Three drops to a boot. Floorboards forget they were ever stepped on."},
	"potion_goblins_regret": {"name": "Goblin's Regret", "source": "new",
		"tooltip": "Pepper, bog garlic and worse. Dab it on a strap and wait for the sneeze."},
	"potion_lantern_eye": {"name": "Lantern-Eye Drops", "source": "new",
		"tooltip": "The dark becomes merely dim. The label begs you not to look straight at the seams."},
	"potion_second_wind": {"name": "Second Wind", "source": "new",
		"tooltip": "A gust from the Starlit Moor, corked. There was a first wind, but somebody opened it."},
	"potion_fen_fizz": {"name": "Fen Fizz", "source": "new",
		"tooltip": "The bubbles rise in rows of eight. The toads swear by it, loudly."},
	"potion_moonmilk": {"name": "Moonmilk", "source": "new",
		"tooltip": "Keeps for a hundred years, or until somebody says the word morning."},
	"potion_stillwater": {"name": "Stillwater Philtre", "source": "new",
		"tooltip": "One sip, and the world holds its breath. The bottle is always fuller afterward."},
	"potion_last_page": {"name": "Last-Page Tincture", "source": "new",
		"tooltip": "Tastes like the end of a good book. You will want to start again."},

	# Floppy artifacts and relics (14)
	"relic_floppy_monolith_key": {"name": "Monolith Key", "source": "icon",
		"tooltip": "Half standing stone, half key. It opens whatever has been waiting longest."},
	"relic_wisp_lantern_familiar": {"name": "Wisp Lantern", "source": "icon",
		"tooltip": "It moved into the lantern by itself and pays rent in light. Answers to any name but Candle."},
	"relic_cove_compass_charm": {"name": "Cove Compass", "source": "icon",
		"tooltip": "It points to the tide, not the north. Cove folk say that is the same as home."},
	"hacker_floppy_monolith_v4": {"name": "The Square Monolith", "source": "model",
		"tooltip": "A standing stone with one corner cut away. Goblins leave spoons at its foot."},
	"hacker_data_shrine_v4": {"name": "The Humming Shrine", "source": "model",
		"tooltip": "There is a hum beneath the stone. Someone still prays here, very quickly."},
	"hacker_glitch_crystal_v4": {"name": "Undecided Crystal", "source": "model",
		"tooltip": "It is not cracked. It is in several places at once, and has not picked one."},
	"hacker_relic_crate_v4": {"name": "Sealed Relic Crate", "source": "model",
		"tooltip": "Packed with great care for a journey nobody took. The inventory lists you."},
	"hacker_terminal_lectern_v4": {"name": "The Answering Lectern", "source": "model",
		"tooltip": "A book with one glowing page. Touch a key, and it asks what you meant."},
	"hacker_ward_pylon_v4": {"name": "Ward Pylon", "source": "model",
		"tooltip": "Four faces, with a lit seam down each. Stand close and your thoughts arrive in order."},
	"relic_little_black_tab": {"name": "The Little Black Tab", "source": "new",
		"tooltip": "It slides one way, then the other. Leave it open and nothing here can change, not even for grief."},
	"relic_silver_shutter": {"name": "Silver Shutter", "source": "new",
		"tooltip": "A sliding door no wider than a thumb. The draught behind it smells of summer and warm dust."},
	"relic_hub_coin": {"name": "Hub-Coin", "source": "new",
		"tooltip": "A steel coin with a square hole, worn smooth by turning. No kingdom ever spent it."},
	"relic_blank_label": {"name": "Blank Label", "source": "new",
		"tooltip": "Paper, ruled in faint blue. Write a name on it and someone in the valley looks round."},
	"relic_bad_sector_shard": {"name": "Unreadable Shard", "source": "new",
		"tooltip": "A sliver of somewhere that is no longer anywhere. Turn it over: it has no other side."},

	# Monster trophies (10)
	"trophy_moss_golem_core": {"name": "Moss Golem Core", "source": "icon",
		"tooltip": "Still sprouting, still stubborn. Set it on a sill and the whole house settles."},
	"trophy_mimic_fang": {"name": "Mimic Fang", "source": "icon",
		"tooltip": "The gold lock came away with it. On quiet nights, the keyhole looks around."},
	"trophy_fen_toad_pearl": {"name": "Fen Toad Pearl", "source": "icon",
		"tooltip": "Surrendered after a very long staring contest. It is warm, and would like to go back."},
	"trophy_sentinel_jaw": {"name": "Sentinel's Jaw", "source": "new",
		"tooltip": "At midnight it clacks, two long and one short. Somewhere, another jaw answers."},
	"trophy_scavenger_sack": {"name": "Scavenger's Sack", "source": "new",
		"tooltip": "String, a bent key, and half a map of this exact sack. A life's work."},
	"trophy_thief_glove": {"name": "Thief's Glove", "source": "new",
		"tooltip": "Six fingers, all of them quick. Check your pockets after reading this."},
	"trophy_raider_horn": {"name": "Raider's War Horn", "source": "new",
		"tooltip": "It plays one note, and most of that is spit. Briarwood still goes quiet for it."},
	"trophy_rattlebag_rattle": {"name": "Rattlebag's Royal Rattle", "source": "new",
		"tooltip": "Buttons, teeth and a stolen bell. Shake it, and every goblin remembers an appointment."},
	"trophy_phantom_hem": {"name": "Phantom's Hem", "source": "new",
		"tooltip": "A scrap of hood with no inside. Its shadow arrives a moment before it does."},
	"trophy_burrow_doorknob": {"name": "Burrow Doorknob", "source": "new",
		"tooltip": "The burrow had no door. The goblins were very proud of the knob."},
}
```

---

## Open questions

1. **Which wizard set is canon?** This bank uses Scholar, Herbalist and Astromancer. `CLAUDE.md` still names the trio Aether, Spark and Loom. No line speaks a wizard's name, so only the IDs would change.
2. **Is the Astromancer crimson or blue?** The brief says crimson, but `portrait_wizard_astromancer.png` wears blue. No line mentions the color.
3. **Which backpack names win?** Tiers 2 and 3 have different names in `cozy_economy.gd` and `cozy_progression.gd`. The tooltips use the `cozy_economy.gd` names, which the UI shows.
