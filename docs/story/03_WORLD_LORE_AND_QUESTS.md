# 1.44 Floppy: World Lore, Collectible Pages & Expedition Quests

> **Narrative bible, part 3.** The folklore of the Moonlit Basin's eight regions, twelve pages to find, and ten questlines built on the systems in `game/cozy_lab/`.
> **Grounded in:** `GAME_DESIGN_SPEC.md`, `ORACLE_BASTION_LORE.md`, `AUDIO_CREATIVE_DIRECTION.md` and the item, chest, crystal and reputation tables in `game/cozy_lab/scripts/` (read 2026-12-30).
> **Scope:** *1.44 MB* is in-world lore and an aesthetic theme. The game is a full Godot PC game; `build/floppy.exe` is the separate jam artifact.
> **Status:** story design. No quest system exists yet. Anything the game cannot do today is marked **NEW** and collected in [section 6](#6-build-notes).

**Contents:** [1. Laws of the valley](#1-laws-of-the-valley) · [2. Gazetteer](#2-gazetteer-of-the-moonlit-basin) · [3. Frontier rumours](#3-frontier-rumours) · [4. Collectible pages](#4-twelve-collectible-pages) · [5. Questlines](#5-ten-expedition-questlines) · [6. Build notes](#6-build-notes) · [7. Shared canon](#7-shared-canon-to-agree-with-parts-1-and-2)

---

## 1. Laws of the valley

The library tome on F2 already says it: *the whole valley is written on one small square seal, 1,474,560 marks, and not one to spare.* Everything below follows from that line. Each law explains a rule the player already lives by, so the lore teaches the game and the game proves the lore.

| What folk say | What the player does | What is true underneath |
|---|---|---|
| **The valley is full.** To add a star, a tree must go. | Watches small things go missing between raids | The disk has no free space |
| **A crystal is a held breath.** It grows where the valley has something to say and no room to say it. | Siphons it for mana and shards | Draining one frees a little room |
| **He writes in the room you leave.** | Hears the whisper: *"Every crystal you drain writes my name deeper."* | The Hacker can only write where someone has freed space |
| **Bring the shards home and the gap closes.** | Turns fragments in for Oracle Standing | The space is filled before he can use it |
| **What is struck out loses only its first letter.** It waits, whole, until something is written over it. | Finds signs and labels with a letter missing | A deleted file loses the first character of its name; the rest stays until overwritten |
| **What is in a goblin's hole stays a thing.** | Recovers stolen loot from a burrow | Goblins are the valley's backup, and only they know it |
| **The little pocket is not on the page.** | Keeps one stack through defeat and theft | It is write-protected, so nothing in the valley can read or change it |
| **Both gates keep the same list.** | Extracts at either Waystone | The disk keeps two copies of its index, in case one is spoiled |
| **Only what is witnessed is written.** | Robs a vault unseen without consequence | No log entry, no crime |

**How to use the third column:** never print it in the game before the ending. Pages, barks and quest text stay in the language of the first column. A player who knows floppy disks should smile; a player who doesn't should just feel that the valley has rules.

### The eight letters

Each region hides one letter. It shows under Reveal (`B` / `~`), scratched in phosphor green where a crystal has been drained. Every region grows at least one crystal every run, so no letter can be missed for good.

| Order | Region | Letter |
|---:|---|:---:|
| 1 | Sanctuary Plaza | **R** |
| 2 | Oracle's Bastion | **E** |
| 3 | Whispering Root-Hollow | **M** |
| 4 | Sunken Waystone Cove | **E** |
| 5 | Emerald Fen | **M** |
| 6 | Starlit Moor | **B** |
| 7 | Briarwood Deep | **E** |
| 8 | Moonfall Ruins | **R** |

The Oracles believe he is writing his name, and he has never denied it. Whether REMEMBER is a name, an order or a plea is left open until the last quest, and even then the player decides.

---

## 2. Gazetteer of the Moonlit Basin

Each entry gives the tale, the detail worth finding, the seam under it, and lines ready for barks or loading screens. **Lure and danger** lists what the build really places there.

| Region | `id` | Banner in the game |
|---|---|---|
| 2.1 Sanctuary Plaza | `sanctuary` | *Moonlit Bridge & Overlook* |
| 2.2 Oracle's Bastion | `citadel` | *Castle Cloister & Keep Terrace* |
| 2.3 Whispering Root-Hollow | `root_hollow` | *Whispering Root-Hollow* |
| 2.4 Sunken Waystone Cove | `waystone_cove` | *Sunken Waystone Cove* |
| 2.5 Emerald Fen | `emerald_fen` | *Emerald Fen & Herbalist Glade* |
| 2.6 Starlit Moor | `oracle_highlands` | *Starlit Moor & Oracle Terrace* |
| 2.7 Briarwood Deep | `briar_deep` | *Briarwood Deep & Goblin Hollow* |
| 2.8 Moonfall Ruins | `sunken_ruins` | *Moonfall Ruins & Catacomb Trail* |

### 2.1 Sanctuary Plaza & the Moonlit Compass Hearth

*"Where the lantern keeps its long watch."*

**The tale.** Nobody lit the Hearth. The first pilgrims came over the bridge out of a white fog and found it burning, with the great compass already set in the paving around it and the stones already warm. They slept in a ring with their feet to the fire. In the morning each of them remembered a slightly different road there.

Wizards who fall anywhere in the valley wake here. Mothers tell it kindly: *the Hearth remembers you as you were when you were last safe.*

**Worth finding.** The compass has eight points and only four long ones. Pilgrims argue about what the short ones are for. None of the eight points quite north.

**The seam.** The rings in the paving are perfectly round and perfectly spaced, and if you stand on one at night it seems to turn very slightly under your boots. The tailor blames the wine.

**Lure and danger.** Miststone, Twilight Caps, Silverleaf, Duskberries, the Pilgrim's Chest. Nothing hunts here.

**Who lives here.**
- **Odalie Thrupp**, Quartermaster and Satchel Tailor. She sews the Safe Pocket into every pack herself and will not say who taught her the stitch.
- **Fennimore Sedge**, keeper of the Herbalist's Cauldron. A gentle worrier. He keeps a spare apron on a hook for somebody and cannot think who.

**Lines.**
- Odalie: *"One pocket for what you'd cry over. Everything else is just luggage."*
- Fennimore: *"Stir it five times round. No, I don't know why five. It minds if you stop at four."*

### 2.2 Oracle's Bastion

*"The Bastion of the Astral Oracles."*

Seven scholars saw the valley unravelling into glowing glyphs and did not run. They built upward from the place where they stopped. Travellers are welcome on the ground floor, tolerated on the second and noticed on the third.

**The Wardens' stair.** No Warden will follow you from one floor to another. Children say they are afraid of heights. In truth each swears the oath to one floor, by name, and off that floor the oath has no words left in it.

#### The Cavern Entrance

**The tale.** The mountain was hollow before the Oracles came, and its amethyst grows only on the side that faces the valley. Pilgrims whisper their names on the way in, so the mountain can hand them back on the way out.

**Worth finding.** Call out, and the echo comes back promptly from the left wall and a moment late from the right.

**Lines.** *"Say it plainly. It only keeps the first letter if you mumble."*

#### F1: the Grand Hall

**The tale.** The great fire has never burned out, because the Wardens feed it one page a night from a book of blank pages. When asked what the book is for, Warden Maren says: *"Room."*

**Worth finding.** The *Oath* plaque in the barracks has a clean rectangle beside it, where a second plaque hung.

**Lure and danger.** Cloister Supply Chest (common goods, free to take). Wardens **Aldric** and **Maren** are on watch.

#### F2: the Cathedral Library

**The tale.** Three thousand books, and every scholar's apprentice learns the same trick: open any two at random and one word will match. The librarians call it courtesy between books. Warden **Osric** has walked the same square of carpet for nineteen years and has begun, privately, to count shelves.

**Worth finding.** The margins. The forbidden parts of the *Oracle Codex Folios* are not in the text. They are in the hurried notes beside it, and the notes are corrections. The corrections are right.

**Lure and danger.** Archivist's Chest (always a Codex Folio), an Aetherite growth, and a shelf that is not a shelf. None of it is sealed, so taking it is not theft.

#### F3: the Oracle Sanctum

**The tale.** High Oracle **Ysolde** and Oracle **Corvin** keep the Scrying Orb. It has never shown the future. It shows what lies underneath, which is worse, because that has already happened.

There were seven scholars. Ask Ysolde where the other five are and she answers, *"Shelved."* She does not seem to be joking.

**Worth finding.** From the balcony at dusk you can see the whole basin. Count the lanterns twice. The totals differ.

**Lure and danger.** The two sealed reliquaries behind the crimson rope (*Astral Ward Grimoire*, *Sector-Zero Astrolabe*), a Voidglass growth and an Astral Heart. Vault Wardens **Sigrun** and **Thane** will warn you once at the rope. They will not warn you at the lid.

**Lines.**
- Ysolde: *"We do not guard these from thieves, little wizard. We guard them from being read."*
- Sigrun: *"The rope is a courtesy. I am the other thing."*

### 2.3 Whispering Root-Hollow

*"Something small is counting coins."*

**The tale.** The roots here belong to a tree nobody has ever found. They come up, look about and go back down. If you lie with your ear to one you will hear counting, very quiet and quite patient. It always stops one short of a number, sighs and starts again.

**Worth finding.** Goblin shelves cut into the roots, each holding exactly one of something: one spoon, one left boot, one door-knocker. They are dusted.

**The seam.** The whispering is loudest where the bark has split and glyphs show through. Goblins hang rags over those splits, the way you would cover a mirror.

**Lure and danger.** Verdant Shards, Moonveil, Gloomroot in the dark end, sometimes the run's Astral Heart. A skeleton walks the path, a Scavenger keeps the Goblin Hoard, and a Thief dens beside **Burrow 1**.

**Who lives here.** **Nub**, a Scavenger with one good ear and a system.

**Lines.**
- Goblin saying: *"One of each. Two is greedy. None is how it gets you."*
- Traveller saying: *"If the Hollow goes quiet, check your bag."*

### 2.4 Sunken Waystone Cove

*"The way out hums under the cliff."*

**The tale.** The tide came in once, a very long time ago, and was so taken with the place that it never quite left. The Waystone was already here. Fishermen say it is not a door but a clerk: it reads you from the hat down, writes out what you are carrying, and lets you go only when the list is finished. It takes five seconds. It has never been hurried.

**Worth finding.** Coins on the sea bed in front of the gate, thrown for luck by people leaving. There are far more coins than there have ever been travellers.

**The seam.** Between channels, the light in the arch ticks. If you hold a River Charm to your ear at the same time, the two count together.

**Lure and danger.** Aether Ferns, Miststone, Aetherite among the rocks, the Drowned Strongbox, sometimes the Astral Heart. One Scavenger, more nervous than you are. The real danger is standing still for five seconds with a full pack.

**Lines.** *"It lets you out with what's on the list. Ask what it does with what isn't."*

### 2.5 Emerald Fen & Herbalist Glade

*"Somebody still waters the garden."*

**The tale.** There is a cottage in the Fen with a swept step, a full kettle and nobody in it. The beds are weeded and the cans are wet each morning. Folk who buy salve in the Sanctuary will tell you the recipe came from the herbalist in the glade, and then stop, and look puzzled, and talk about the weather.

Every jar in the cottage carries the same tidy label: **`·ILLOW`**. The space before the I is the width of one letter.

**Worth finding.** Small muddy footprints lead from the well to the flower beds. They are three-toed.

**The seam.** At night the reeds lean all one way for a moment, like a page about to be turned.

**Lure and danger.** The richest foraging in the basin: Silverleaf, Duskberries, Twilight Caps and Moonveil, plus a sure Verdant Shard and the Herbalist's Coffer. A Scavenger potters nearby. A Thief dens beside **Burrow 2**.

**Lines.**
- Fennimore: *"I learned everything I know from... it's on the tip of my tongue. Has been for years."*
- Carved on the gate: *TAKE WHAT YOU NEED. WATER WHAT YOU TAKE.*

### 2.6 Starlit Moor & Oracle Terrace

*"The stones kept count of the stars."*

**The tale.** Before the Bastion had a roof, the scholars worked here on their backs in the heather. They raised one stone for each star they were sure of. The stones still stand in their ring. Most of the stars do not.

Shepherds will not count stars aloud on the moor. It isn't fear. It is manners, like not asking a widow the date.

**Worth finding.** Starbloom Lilies on the terrace all face the same way, toward a patch of sky with nothing in it.

**The seam.** Some nights a new star is lit in that empty patch, slightly too square. By morning a tree is missing from the ridge, and nobody can agree which one.

**Lure and danger.** Starbloom, Aether Fern, a sure Aetherite on the ledge, the Stargazer's Cache and the second Waystone. Nothing lives here at all. Players will find the quiet harder to trust than the goblins.

**Lines.** *"Two gates, one list. My gran said if ever they disagree, use neither."*

### 2.7 Briarwood Deep & Goblin Hollow

*"The trees lean in to listen."*

**The tale.** The camp by the brazier was a family's house. The Raider Goblins who live there now have kept the height-marks on the door-frame and added their own, lower down. Ask what became of the family and the oldest Raider will say, quite seriously, *"What family?"*, and then sit with its back to you for a while.

The Raiders do not guard the camp from thieves. They bang their pots at the dark between the trees, where a path used to be.

**Worth finding.** The nameplate over the door: **`·RESWICK`**. A goblin has tried every letter it knows in front of it, in charcoal.

**The seam.** Voidglass grows by the root grotto, black and purple and very pretty. Birdsong stops a few steps before you reach it, as if cut with scissors.

**Lure and danger.** Sure Voidglass, Gloomroot, Moonveil, the Grotto Strongbox and the Raiders' Plunder. Two Raiders who call to each other, a skeleton at the grotto and a Thief beside **Burrow 3**. This is the hardest pocket in the basin.

**Lines.**
- Raider war-cry, loosely: *"OURS! STILL OURS! STILL HERE!"*
- Traveller saying: *"They don't lean in to listen. They lean in to hide you."*

### 2.8 Moonfall Ruins & the Sector-Zero Seams

*"The abbey sank and went on singing."*

**The tale.** The monks of Moonfall sang the same hymn every night for three hundred years. It had no god in it and hardly any tune. It was a list of everything in the valley, sung so that somebody would notice if a line came up short. One night a line did. They stopped to look for it, and the ground went out from under the abbey like a drawn breath.

The hymn still rises through the paving. It halts at the same place every time.

**Worth finding.** An obelisk whose carved runes change when nobody is touching it. Between verses, they form a column of figures that never quite adds up.

**The seam.** The deepest cracks in the basin are here, and scholars and looters alike call them the Sector-Zero Seams, certain that the beginning of the world lies directly beneath. They are wrong about where, and they have dug in the wrong place for a century. What reaches the surface here is a minor leak. The breach itself is the Sector-Zero Rift, far to the north-east `(622, -612)`. See [Quest 10](#quest-10-where-the-astrolabe-points).

**Lure and danger.** Three Starblooms, an Aether Fern, Aetherite by the shore and the Abbot's Chest, which now and then holds a Fractured Crown. Two Raiders, and one skeleton on a beat that would exactly fit a choir aisle.

**Lines.**
- The Hacker, here and nowhere louder: *"Mind the seams, wizard."*
- Pilgrim saying: *"Hum along if you like. Don't finish it."*

---

## 3. Frontier rumours

Hooks for the larger world. All original geography. Each can be planted in the present map with one prop or one line, long before the land behind it exists.

| Frontier | Rumour | Plant it today |
|---|---|---|
| **The Academy Causeway** (beyond the Fen) | The Academy forbids Voidglass, pays well for it and has not answered a letter in eleven years. Its bells still ring for lessons. | A milestone on the East Cavern trail: *ACADEMY, 1 DAY.* The *1* has been recarved many times. |
| **The Bell-Drowned Coast** (beyond Moonfall) | The abbey was one of nine. The others sank further out, and on still nights they answer in turn, like a roll being called. | One extra bell in the Ruins' night ambience, always from the south. |
| **The Leaning Weald** (beyond Briarwood) | A black slab fell among the trees, or the trees grew up around it to hold it down. Raiders will not say its name because they are not sure it has lost one. | A Briarwood treeline that leans outward, away from something. Suits the existing `monolith_wreck.glb`. |
| **Shutter Pass** (behind the Bastion's mountain) | A gate of brass as wide as a valley, made to slide and not to swing. It has been open for all of history, and the hinge-side is polished with use. | A flash of brass on the skyline, seen only from the F3 balcony. |
| **The Second Face** (nowhere on any map) | Every page has a back. Pilgrims who fall asleep on the compass dream of the same valley with the river running the other way and somebody else's lamps lit. | Under Reveal, the Cove's water reflects a lantern that has no lantern above it. |

**The Second Face is the big one.** Quests 8 and 10 both point at it: it is where the thing the valley has lost might be found instead of only mourned.

---

## 4. Twelve collectible pages

**Format.** `Tooltip` fits an item description (under 95 characters). `Page` fits the existing `LORE` entry and `push_page()` toast (under 240 characters; today's plaques run 159 to 206). `Found` is a suggestion.

### Oracle Codex Pages

The scholars' voice: careful, precise, and sad only by accident.

#### C1. Of the Ruling of the Valley
- **ID:** `page_codex_ruling` · **Found:** F2 Library, any reading desk
- **Tooltip:** A ruled leaf, blank but for one mark repeated. It is meant to be blank.
- **Page:** *Before the first tree, the valley was ruled like parchment: eighty rings, two faces, eighteen leaves to a ring. Every leaf was filled with the same mark, so that we should know empty from lost. We no longer always know.*

#### C2. Of the Measure of a Leaf
- **ID:** `page_codex_measure` · **Found:** F2, inside the hidden vault
- **Tooltip:** A scholar's table of weights. The entry for grief has been rubbed through.
- **Page:** *Each leaf holds five hundred and twelve marks. A robin takes forty leaves. A grudge takes three. Grief we could not measure, for it would not stay on its own leaf, and kept being written over the one beside it.*

#### C3. Of Striking Out
- **ID:** `page_codex_striking` · **Found:** F3 study alcove
- **Tooltip:** Someone has underlined "whole" twice, and then the word "until".
- **Page:** *A thing struck out is not burned. The valley takes the first letter of its name and forgets the road there. It waits, whole, until something is written over it. So write carefully. So write small.*

#### C4. Of Crystals, and Why We Count Them
- **ID:** `page_codex_crystals` · **Found:** Arcane Spell Lectern, after the first fragment is turned in
- **Tooltip:** A shard ledger. The column headed "Returned" is much the shorter one.
- **Page:** *A crystal is the valley holding its breath round a thing it has no room to say. Drain it, and a little room is left behind. Bring us the shards and we close that room. If we are slow, he fills it first.*

### Ancient Hacker Sector-Logs

His voice: an unhurried old scholar with something mechanical in the pauses. He is never angry and never explains himself. Parchment outside; read them under Reveal and the header line turns phosphor green.

#### H1. Leaf the First
- **ID:** `page_sector_first` · **Header:** `LEAF 0001 . READ . WHOLE` · **Found:** Root-Hollow, behind a goblin's rag
- **Tooltip:** Warm vellum. Hold it flat and it tries, very gently, to turn.
- **Page:** *I set my ear to the ground and heard the valley turning: five times in a second, and never a stumble. They call it wind. I had not the heart to correct them.*

#### H2. The Leaf That Would Not Answer
- **ID:** `page_sector_bad` · **Header:** `LEAF 0719 . READ . . READ . . . READ` · **Found:** Briarwood, beside the grotto Voidglass
- **Tooltip:** The same question in the same hand, nine times. No reply is recorded.
- **Page:** *There is a leaf I cannot read. Nine times I asked, and nine times the arm went home and came back empty. I have marked it bad, so that no one will build there. I visit often. I think it was a door.*

#### H3. On the Adding of Stars
- **ID:** `page_sector_stars` · **Header:** `LEAF 1440 . WRITE . WHOLE` · **Found:** Starlit Moor stone ring, **only after Quest 9** (it gives away the twist)
- **Tooltip:** A star chart, dated before there was anyone to draw one.
- **Page:** *They count each tree I strike out. Who counted the stars struck out to plant them? I was here when the sky was full. I am not adding, little sparks. I am putting back.*

#### H4. The Latch in the Corner
- **ID:** `page_sector_latch` · **Header:** `LEAF 2879 . LAST` · **Found:** Moonfall Ruins, deepest seam
- **Tooltip:** A drawing of a tiny latch. The thumbprint beside it is quite recent.
- **Page:** *In the world's corner is a small latch. Slid one way, nothing more is lost, and nothing more is written. Twice I have had my thumb on it. Someone must want tomorrow more than I want yesterday.*

### Goblin Burrow & Traveller Field Notes

#### G1. Nub's Inventory
- **ID:** `page_goblin_inventory` · **Found:** Burrow 1, Root-Hollow
- **Tooltip:** Charcoal on bark. The spelling is dreadful and the count is exact.
- **Page:** *SPOON, one. BOOT, one. LADY'S NAME, most of. Put in hole. Hole is good. Things in hole stay things. Do not tell tall hats why we take. Tall hats get sad and then they are no fun to run from.*

#### G2. How to Rob a Hat
- **ID:** `page_goblin_rob` · **Found:** Burrow 2, Emerald Fen
- **Tooltip:** A training manual, chewed at one corner by somebody bored.
- **Page:** *Go BEHIND. Reach. Count one. If hat turns, RUN. Take the dearest, dearest goes first when the sky does it. Not bottles. Bottles sing. Not the little pocket. There is no little pocket. We looked.*
- **Also a tutorial.** Every line is a true rule: the 1.0 s tug, the dearest item first, consumables ignored, the Safe Pocket immune.

#### G3. Pinned to a Lantern Post
- **ID:** `page_traveller_count` · **Found:** the Moor trail
- **Tooltip:** A traveller's note to self, underlined hard enough to tear.
- **Page:** *Passed the village sign again. ·RESWICK. I am sure it had another letter on Tuesday. I am sure there was a village on Tuesday. Counted my party at the gate and wrote it here so I can check: FOUR.*

#### G4. To Whoever Finds This Satchel
- **ID:** `page_traveller_satchel` · **Found:** Waystone Cove, near the gate
- **Tooltip:** The satchel is empty. The advice in it is not.
- **Page:** *Tuck away the one thing you'd cry over. The rest is the valley's until the gate has read it. I stood in the ring to the count of four, and turned to fight a noise. Four is not five. Let it be a noise.*

---

## 5. Ten expedition questlines

**How they fit together.** One mystery runs under all ten: *what has the valley lost, and who is really putting it back?* Quests 1 to 4 teach one system each. Quests 5 to 8 put two systems against each other. Quests 9 and 10 ask the player to choose.

| # | Title | Giver | Main system | Opens after |
|---:|---|---|---|---|
| 1 | Three Small Thefts of Light | Oracle Corvin | Siphoning, Standing | Start |
| 2 | Bait and Stitch | Odalie Thrupp | Safe Pocket smuggling | Quest 1 |
| 3 | The Herbalist's First Letter | Fennimore Sedge | Foraging, brewing | Start |
| 4 | What the Small Ones Keep | Nub the Scavenger | Burrow rescue raid | First item lost to a Thief |
| 5 | The Shelf That Is Not a Shelf | Warden Osric | Library exploration | Quest 1 |
| 6 | An Unwitnessed Thing | High Oracle Ysolde | Stealth heist vs. Standing | Quest 5 |
| 7 | One Short Tonight | The singer in the Ruins | Rare brew, combat restraint | Quest 3 |
| 8 | Both Gates, One Bell | The Pilgrim Bell | Waystone extraction | Quest 7 |
| 9 | Not on the List | The Ancient Hacker | Safe Pocket smuggling, choice | Quests 4 and 8 |
| 10 | Where the Astrolabe Points | The Sector-Zero Astrolabe | Everything | Quests 6 and 9 |

**Standing along the way.** A player who hands the Oracles everything these quests put in their path earns 105 (Quest 1) + 110 (a Voidglass, Quest 2) + 120 (a Folio, Quest 5) + 180 (the Grimoire, Quest 6) = **515**. That is just past the 500 needed for Trusted, in time for Quest 10. A player who keeps things for spells and gear arrives as a thief instead. Both are meant to work.

---

### Quest 1: Three Small Thefts of Light

- **Giver:** Oracle Corvin, F3 Sanctum. He also leaves the request at the Spell Lectern for anyone who has not climbed that far.
- **Pitch:** *"Every wizard drinks from the crystals. I ask only that you drink where I can see, and bring me back the glass."*

**Objective**
1. Siphon a **Miststone** in the Sanctuary, an **Aetherite** on F2 of the Bastion and a **Verdant Shard** in Root-Hollow.
2. Extract with at least one fragment of each.
3. Turn one of each in at the Arcane Spell Lectern.
4. *Optional:* return to each spent place and look at it under Reveal.

**The tension.** Siphoning holds the wizard still, and Root-Hollow has a Thief and a skeleton on the path. The player learns to clear or time a spot before starting.

**Twist.** The three spent places read **R**, **E** and **M**. Corvin asked for those three on purpose; he has seen them before. Pressed, he admits the Oracles do not know what the word is. *"We had hoped you would tell us it was a short one."*

**Reward hook.** 15 + 30 + 60 = **105 Standing**, exactly enough to become a **Seeker** (100). That alone opens the Scroll of Astral Recall in the shop, the Aether Snare at the Lectern and a 5% discount at the stalls. Also unlocks page **C4**. No extra payment needed: the rank is the prize.

---

### Quest 2: Bait and Stitch

- **Giver:** Odalie Thrupp, Satchel Tailor Stall
- **Pitch:** *"I need a piece of Voidglass out of Briarwood. The Academy would have my needles for it, so it goes in the little pocket. And carry this purse for me. In the big pocket, dear. Where it shows."*

**Objective**
1. Carry **Odalie's Purse** (**NEW** item, worth 60 g) in the main satchel, and nothing dearer beside it.
2. Siphon the Voidglass by Briarwood's root grotto and move the fragment into the **Safe Pocket** at once.
3. Let the Briarwood Thief take the purse and get clean away.
4. Extract with the Voidglass.

**The tension.** A Thief always takes the *dearest* thing in the main satchel. The player must keep the pack cheap in the richest pocket on the map, and walk past good loot to do it. At this stage the Safe Pocket is one slot, so the Voidglass needs it.

**Twist.** The purse was never bait. Inside is thread, a thimble and a letter. Odalie has been posting parcels to the goblins for years this way, because it is the only delivery they trust. They taught her the pocket stitch.

**Reward hook.** 2 Verdant Fragments, 2 Silverleaf and 140 g: all the materials and half the gold for the **Arcane Explorer's Pack**, which brings the second Safe Pocket slot. The Voidglass is the player's to keep, sell (190 g) or turn in (+110 Standing). Odalie only wanted to know it could be done.

---

### Quest 3: The Herbalist's First Letter

- **Giver:** Fennimore Sedge, Herbalist's Cauldron
- **Pitch:** *"There's a cottage in the Fen that's always out of salve. I don't know how I know that. Would you take one over?"*

**Objective**
1. Forage 2 **Silverleaf** and 1 **Moonveil** in the Fen and extract with them.
2. Brew a **Greater Herbal Salve** (15 g).
3. Leave it on the step of the empty cottage.
4. Come back on a later expedition. The salve is gone, and an **Ash Scroll** lies in its place.
5. Read the scroll at the Lectern and choose the missing letter for the label `·ILLOW`: **B**, **P** or **W**.

**The tension.** Gentle on purpose. The Fen's Thief will not touch the bottled salve but will happily take the Moonveil before it is brewed.

**Twist.** The Ash Scroll's one line, copied out four hundred times, is a name: **WILLOW**. Someone wrote it over and over so it could not be overwritten. The writer was a Fen Scavenger who cannot read. It copied the shape from a jar, with the letter still on it, and has watered her garden every night since. Goblins call her Pillow. They say it is what the word looks like.

*Choosing wrong is allowed.* The label takes the wrong letter for one expedition, the garden droops, and the goblins are visibly embarrassed for you.

**Reward hook.** 1 **Glowing Aether Fern** and 100 g. Fennimore remembers whose apron it is. From then on the garden grows one extra Starbloom Lily each run (**NEW** forage spot).

---

### Quest 4: What the Small Ones Keep

- **Giver:** Nub the Scavenger, by a note pushed under your satchel flap
- **Trigger:** the first time a Thief escapes with something of yours
- **Pitch:** *"TALL HAT. Your shiny is in hole. Is SAFE in hole. Come get if you must. Wipe feet."*

**Objective**
1. Follow the glint to that Thief's **burrow** and recover the stolen item before starting a new expedition.
2. Look at what is lying beside it.
3. *Second stage, a wager:* on one expedition, be robbed by all three Thieves and win everything back from all three burrows, then extract.
4. *Third stage:* leave one item of your own in a burrow, on purpose.

**The tension.** The first stage is a detour with a full pack through a Thief's own territory. The wager turns the map into a circuit: Root-Hollow, Briarwood and the Fen are on opposite sides of it, and each successful theft leaves the player poorer for the next.

**Twist.** Beside your loot are things nobody remembers: a door-knocker for a house that isn't there, a birthday ribbon with half a name. Goblins do not steal out of greed. Whatever is underground in a burrow cannot be struck out, and they take the dearest thing first because that is what goes first *"when the sky does it."* They have been saving the valley one spoon at a time and are too proud to say so.

**Reward hook.** Stage 1: page **G1**. Stage 2: a **Cobalt Mirror** (110 g) and 2 **Gloomroot**. Stage 3: the title **Burrow-Friend**, and from then on burrow glints can be seen from much further away (**NEW**). Whatever you leave behind matters in Quest 9.

---

### Quest 5: The Shelf That Is Not a Shelf

- **Giver:** Warden Osric, F2 Library
- **Pitch:** *"My oath says I guard this floor and all its shelves. I have counted them for nineteen years. I am one shelf over. I would take it as a kindness if you did not tell Maren."*

**Objective**
1. Read the *On Forbidden Spells & Outsiders* tome, which gives the clue.
2. Find the false shelf and enter the **Hidden Vault**.
3. Open the Hidden Vault Coffer (always an **Orchid Codex** and a **Scroll of Astral Recall**).
4. Bring one **Oracle Codex Folio** from the Archivist's Chest to the Lectern and compare the margins.

**The tension.** Nothing here is sealed, so no alarm can sound. But the player does not know that, and Osric's patrol passes the doorway. It should feel like a heist and turn out to be a favour, so that Quest 6 can be the real thing.

**Twist.** The margin notes in the Folio and the notes on the vault wall are in one hand, and it belongs to none of the seven scholars. The notes correct the Oracles' work. Every correction is right. The Order has been quietly copying them into its fair editions for longer than anyone will say.

**Reward hook.** Keep the Orchid Codex (265 g) and the Recall scroll. The Folio is a real decision:
- **Turn it in** for +120 Standing; or
- **Keep it.** It is an ingredient of **Starlight Nova**, and simply owning one opens the Aether Snare to a wizard without the rank.

---

### Quest 6: An Unwitnessed Thing

- **Giver:** High Oracle Ysolde, in private
- **Pitch:** *"I want you to rob me. Tonight, and well. If my Wardens see you I shall be shocked and appalled, and I will not lift a finger."*

**Objective**
1. Reach F3 with the vault still sealed.
2. Learn Vault Warden **Sigrun**'s round. Crossing the rope earns a warning, and a warning is not yet a crime.
3. Open the **Astral Ward Reliquary** while no Warden can witness it, and take the **Astral Ward Grimoire**.
4. Get out and extract. The Grimoire asks who you are. Answer it, or don't.
5. Decide who gets the book.

**Three ways it can go**

| | What happens |
|---|---|
| **Unseen** | No alarm, no loss, no record. The whole haul is clean. |
| **Seen** | 65 Standing lost, a bounty of at least 342 g (60% of the haul), and **Wanted** in every raid until it is cleared. |
| **Blood drawn** | Striking a Warden costs 80 Standing and 180 g. Felling one costs a further 140 and 320 g. Ysolde will not speak to you until you are pardoned. |

An Aether Snare or a Time-Stop Ward slows a Warden without harming one, so neither counts as an attack. That is the intended emergency exit. So are the stairs: Wardens do not follow between floors.

**Twist.** Only what is witnessed gets written, and the Hacker reads everything that is written. Ysolde needed one thing in the valley moved without a record of it, so that the true Grimoire could be somewhere he does not know to look. The one that will be sitting in the reliquary on your next raid is a copy. She has told Sigrun none of this. If you were caught, she lets the bounty stand, because pardoning you would explain it.

**If you were seen: Restitution.** Warden Maren finds you a way back. Pay the fine, or bring the Lectern any **Penance Relic** worth 100 Standing or more: a Voidglass Fragment (110) or a Codex Folio (120) will do. So will the stolen Grimoire (180), which clears your name for stealing it. *"The ledger does not ask where a gift has been,"* says Maren, not smiling very hard.

**Reward hook.** The choice of the book is the reward:
- **Return it to Ysolde's keeping at the Lectern:** +180 Standing.
- **Keep it:** holding it opens **Starlight Nova** to a wizard who is not yet an Acolyte.
- **Sell it:** 310 g, and Odalie raises an eyebrow for the rest of the game.

The reliquary's **Scroll of Time-Stop Ward** is yours in every case.

---

### Quest 7: One Short Tonight

- **Giver:** the voice under the Moonfall paving
- **Pitch:** *The hymn climbs, and climbs, and stops one note early. Something in the dark clears a throat it does not have, and begins again.*

**Objective**
1. Dig a **Secluded Gloomroot** in Root-Hollow or Briarwood and pick a **Starbloom Lily** from the Ruins or the Moor.
2. Brew a **Deep Gloomroot Tonic** (45 g).
3. Carry it to the shrine in the sunken nave **without destroying the skeleton** that walks the aisle.
4. Leave the tonic and step back.

**The tension.** The skeleton attacks as usual. The player must hold it off with Snare, Aegis and a careful staff-shove while two Raiders are within earshot. The tonic is also the best emergency drink in the game (+45 health, +45 mana), and there will be a moment when drinking it looks very sensible.

**Twist.** The tonic *"puts you back as you were a while ago."* For about a minute the skeleton is **Abbot Perrin**, who does not know that he died and is mostly annoyed about the state of the floor. He finishes the hymn. It is the nightly count of everything in the valley, and he frowns at the total. *"We're one short tonight. It's a person, I think. Do ask at the gates, they keep a list."* Then he picks up his patrol where he left it.

**Reward hook.** A **Sanctuary Ward Charm** (6 s Aegis), and the Abbot's own **Pilgrim Bell**, which opens Quest 8. For the rest of that expedition he nods as you pass (**NEW**: he ignores the player until the run ends).

---

### Quest 8: Both Gates, One Bell

- **Giver:** the Abbot's Pilgrim Bell. It has no clapper. It rings once, softly, as you step into a Waystone ring.
- **Pitch:** *"Pilgrims swear it still rings when a door opens far away."* Now it does, and it is not this door.

**Objective**
1. Extract at the **Cove** with the Abbot's Bell in the main satchel. The gate reads its list aloud.
2. On another expedition, extract at the **Moor** with the bell. That gate reads its list too.
3. Compare them.

**The tension.** The bell must be in the *main* satchel, because the gate does not read the Safe Pocket. It weighs 1.2 kg, a Thief can take it, and it is lost on defeat. A player used to tucking away the important thing must carry this one in the open twice. The Moor is quiet, but the road to it is not: over the Bastion's ridge, or up through Briarwood.

If it is lost, the Abbot has another. He is vague about how many.

**Twist.** The two lists should be identical. The Cove's ends with your name. The Moor's has one line more, a traveller who stepped into the ring and was never read out at the other end: **`·ILLOW`**. The herbalist was not killed and was not quite erased. She was leaving, and someone needed the room while she was still between the gates.

**Reward hook.** A **Scroll of Astral Recall** and an **Aether Focus** (140 g). Fennimore, told the news, begins setting out two cups. This is the first solid hint of the **Second Face**.

---

### Quest 9: Not on the List

- **Giver:** the Ancient Hacker, through a terminal lectern half sunk in the deepest Moonfall seam. It answers only under Reveal.
- **Pitch:** *"The gate reads your satchel, little spark. It does not read your pocket. You have noticed. So have I. Carry one leaf out for me, and tell the clerk nothing."*

**Objective**
1. Take the **Unlisted Leaf** (**NEW** item) from the seam.
2. Put it in the **Safe Pocket**. In the main satchel it fades within a minute, because everything there is being read.
3. Extract. The summary does not mention it.
4. Read it. Then choose who gets it.

**The tension.** The Leaf fills a Safe Pocket slot, so something else precious must ride in the open. The whispers stop completely for the whole run, which is much worse than hearing them.

**Twist.** It is a list of everything ever struck out. Near the bottom are `·RESWICK` and `·ILLOW`. But the first page, in a much older hand, is stars. Hundreds of them. The sky was full once, and it was emptied to make room for the valley's rivers and trees and people. The library's tome is accurate: for every star he adds, a tree or a memory must go. It leaves out which was there first.

**Choice and reward hook**

| Give the Leaf to | What it means | Reward |
|---|---|---|
| **The Oracles** (Lectern) | The Order learns that its oldest record is incomplete. Ysolde already knew. Corvin did not. | A **Void Prism** (290 g) and Corvin's trust in Quest 10 |
| **The goblins** (any burrow) | The list goes underground, where it cannot be altered by anyone. Whatever you left there in Quest 4 has been polished. | A **Moonbone Idol** (240 g). If you are a Burrow-Friend, one Thief brings back something it stole |
| **The Hacker** (back to the seam) | He thanks you, and sounds surprised to have needed to. | A **Scroll of Chain Surge** (280 g). For one expedition, no new star is lit |

All three unlock page **H3**. None is labelled good or evil, and nobody congratulates you.

---

### Quest 10: Where the Astrolabe Points

- **Giver:** the Sector-Zero Astrolabe itself. *It charts no sky, only the place where all begins.*
- **Pitch:** Corvin, very quietly: *"Everyone who wants that thing means to carry it to Moonfall. I would like somebody to go and see where it points, before one of them does."*

**Objective**
1. Take the **Astrolabe** from its reliquary, by one of two roads:
   - **Trusted** (500 Standing): the Vault Wardens greet you by name and step aside.
   - **Anyone else:** steal it, unseen or otherwise. It weighs 2.4 kg and is worth 620 g, so it is the first thing any Thief will reach for.
2. Carry it to the deepest seam at **Moonfall Ruins**. All eight letters can now be read.
3. Raise it under Reveal. The needle does not point down. It swings right round and points back the way you came.
4. Follow it.

**The tension.** This is the whole game in one trip: the vault, the length of the map, Raiders at the nave, and a legendary in a slot that must be shown to be used. It fits in the Safe Pocket while travelling, but it has to be out to be read.

**Twist.** The needle leads across the river, over the Moonlit Bridge and into the Sanctuary, and trembles over the Compass Hearth. Sector-Zero was never under Moonfall. A thread of it leaks up here, beneath the fire where you wake up every time you fall. Then the needle steadies and points on along the same line, north-east, to the Rift `(622, -612)` where it truly lies open. The rings in the paving are the rings the valley was ruled with. The eight points of the compass, read under Reveal in the order of the regions, spell **REMEMBER**.

That word is the first thing written in the world, and it is not his. He has only been tracing over it, one drained crystal at a time, because it was fading.

**Choice and reward hook**

| Choice | What follows | Reward |
|---|---|---|
| **Return it to the Oracles** | It goes back behind the rope, and now they know what they are guarding. Ysolde moves her chair to the Hearth. | +300 Standing |
| **Set it into the Hearth** | The compass turns one notch. The fire burns the same, but the shadows in the plaza now fall as if from a second moon. | The first way toward the **Second Face** (frontier hook) |
| **Hold it out to him** | He appears at the edge of the light, no bigger than you. He looks at it for a long time. *"No. You had better keep it. I should only use it."* | He answers one question. It is the first time he has used the word *please*. |

In every case the player receives an **Astral Heart**, the rarest ingredient of the **Astral Heart Core** (which also takes 1 Voidglass and 850 g). It ticks once a second. In the Sanctuary, for the first time, something under the floor ticks back.

---

## 6. Build notes

### Problems found in the present build

These two would stop quests from working as written. Both were read from the code and measured, not play-tested.

1. **The vault cannot currently be robbed unseen.** `_find_witness()` in `cozy_guards.gd` tests only the floor and a 14 m distance, although the design spec also asks for line of sight. At every stop on her round, Sigrun is between 11.7 and 13.5 m from both reliquaries, so she always witnesses the theft. (Thane is never nearer than 16.4 m.) *Quests 6 and 10 need this fixed.* Options: give Sigrun a stop well outside 14 m, such as the west study alcove if the path is clear, or add a real sight test. The second matches the spec.
2. **Trusted wizards are still treated as thieves.** `_report_theft()` in `cozy_main.gd` runs whenever a protected chest is opened and never checks for vault access. A Trusted wizard is welcomed at the rope and then marked Wanted at the lid. *Quest 10's honest road needs an exemption.*

### What each quest can listen to

| Need | Already in the game |
|---|---|
| Fragment, Folio or Grimoire turned in | result of `turn_in_oracle_relic()` |
| Chest opened | `chest_opened` signal, with the chest's id |
| Theft seen or unseen | `report_theft()`, then `was_last_theft_witnessed()` |
| Item lost to a burrow | `on_loot_stashed_fn` (region, item, position) |
| Item recovered | `recovered` in the result of `burrows.step()` |
| Brew made | result of `craft_recipe()` |
| Extraction, and at which gate | `extraction_completed`, with `waystone_pos` |
| Page read | `push_page()` through the `LORE` list |

### What is new, cheapest first

| Addition | Used by |
|---|---|
| Quest progress saved in the profile, and a way to grant gold and items | All |
| Lore pages placed outside the Bastion | Pages H1, H2, H3, H4, G1 to G4 |
| Two items: Odalie's Purse, Unlisted Leaf | 2, 9 |
| One verb, **Hold F: Leave**, at a marked spot | 3, 4, 7, 9, 10 |
| Letters shown under Reveal at spent crystals | 1, 10 |
| Named speech for Osric, Odalie, Fennimore, Nub (text only) | 2, 3, 4, 5 |
| One skeleton that can be calmed | 7 |
| Gates that read out a list | 8 |
| The Hacker present at the Hearth | 10 |

A first playable set is **Quests 1, 3 and 4 (first stage)**. They need no new creature behaviour and cover siphoning, foraging and burrow recovery.

Models already in `models_v4_pack/` that suit these stories: `hacker_terminal_lectern_v4` (Quest 9), `ruin_stone_obelisk_v4` (Ruins), `hacker_phantom_v4` (Quest 10).

---

## 7. Shared canon to agree with parts 1 and 2

This part was written without sight of the other two. Please check these before anything is voiced.

| Introduced or assumed here | If another part disagrees |
|---|---|
| **New names:** Odalie Thrupp, Fennimore Sedge, Nub, Abbot Perrin, Willow, the lost village `·RESWICK` | Rename freely, except **Willow**. Quest 3 needs a name that is still a word, or nearly one, with its first letter changed. |
| **Existing names kept:** Ysolde, Corvin, Aldric, Maren, Osric, Sigrun, Thane | From `cozy_castle.gd`. Do not change. |
| **The three wizards** are never named here | Quest text works for any of them, solo or as a trio. |
| **The Hacker's motive:** he is restoring stars that were removed to make the valley | Quest 9 rests on this. It is a motive only, and a morally gray one: an archivist salvaging a failing disk. His origin, true name and fate are left to the other parts. |
| **Sector-Zero:** the primary breach is the north-east Rift `(622, -612)`. Moonfall Ruins and the Compass Hearth are minor leaks | Locked in Phase 8. Do not change. |
| **The Hacker's body:** wizard-sized. The `3.2 m` Avatar at the Rift is an armored construct shell he wears | Locked in Phase 8. In Quest 10 he comes to the Hearth without it. |
| **Raider Goblin** is the full name; *Raider* is the short form | Locked in Phase 8. |
| **REMEMBER** predates him, and he is tracing it | Quest 10 rests on this. His line *"writes my name deeper"* can stay: he has let people assume it is his name. |
| **Five of the seven scholars** are missing (*"Shelved"*) | Left open on purpose. One of them may be the Hacker if part 2 wants it, but then change the line in Quest 5 that says the handwriting is none of theirs. |
| **Goblins are the valley's backup** | Quests 3, 4 and 9 rest on this. Any goblin villainy elsewhere should allow for it. |
