# Floppy Quest: Three Wizards vs. the Hacker Man

A complete standalone game that fits on a 1.44 MB floppy disk
(**1,747,560 bytes**, hard limit). Windows, no engine, no runtime to install.

Three young wizards hunt the Hacker Man, who bypasses magic with impossible
powers. What the world calls magic is ancient technology; he is the last person
who still understands the system, and he exploits it.

## Requirements

**To play:** Windows 10 or later. Nothing to install. `floppy.exe` imports
`kernel32`, `user32`, `gdi32`, `winmm` and the Universal CRT — all of which are
part of the OS — so the shipped 91,648 bytes are the entire game.

**To build:** [Zig](https://ziglang.org) 0.16+, used only as a C compiler
(`zig cc`).

```bash
winget install zig.zig
```

## Build

```bash
powershell -File tools\build.ps1
```

Outputs `build\floppy.exe` and prints the size against the floppy limit. The
build fails if the shipping footprint exceeds 1,747,560 bytes.

## Measure without rebuilding

```bash
powershell -File tools\size.ps1
```

## Run

```bash
.\build\floppy.exe
```

| Key | Action |
|---|---|
| Arrows / WASD | Move |
| Z / Space | **Bolt** — interrupt. Stuns anything; probes wards. |
| X | **Sigil** — assert a block on the tile you face. |
| C | **Decoy** — fork yourself; watchers follow the copy. |
| P | Pause |
| M | Mute |
| R | Restart room |
| Esc | Quit |

Renders at 256×144 internally, integer-scaled and letterboxed so pixels stay
square at any window size.

**Current state: packaged. Complete loop, start to reveal, played end to end.**

| Stage | Teaches | The lesson |
|---|---|---|
| 0 · The Ward | Bolt | Force fails. It flares before it opens, exactly like the beast flares before it charges. Read the gap. |
| 1 · The Sigil | Sigil | A socket needs weight, and you cannot be in two places. Shield the sentry's lane on the way out. |
| 2 · The Decoy | Decoy | Watchers resolve to whatever they last saw. Give them something else to resolve to. |
| 3 · The Hacker Man | Everything | He has your three verbs and he is faster. He is only open mid-call — interrupt him three times. |

Verbs unlock one per stage and carry forward. Death is instant-retry: you and
the room both reset, so you never respawn into a chase already in progress.

He flares before every call, exactly like the ward and the beast did. His
copies never flare — that is how you tell which one is him.

When he falls, the world does not change. Only your ability to read it: the
palette turns to phosphor, the runes on the stones resolve into hex, and the
words for things stop being the polite ones.

## Layout

| Path | What |
|---|---|
| `src/main.c` | The entire game. Win32 + GDI, software renderer. |
| `tools/build.ps1` | Release build + size gate. |
| `tools/size.ps1` | Size measurement only. |
| `build/` | Shipping footprint. This is the jam submission. |
| `SIZE.md` | Running byte budget and milestone log. |
| `CLAUDE.md` | Standing project constraints. |

## Audio

**There is currently no music.** A Moog-style bed — detuned saws through a
swept resonant low-pass, built by measuring a reference recording — was written
and then removed: it dominated the atmosphere more than the room did. The
filter and the sequencer are gone rather than muted, and the audio direction is
open again. The measurements that produced it are kept below so it can be
rebuilt without starting over.

What remains is the effect engine: square, triangle, sawtooth and noise voices
with exponential envelopes, synthesised at runtime through `waveOut` and mixed
into a polled buffer from the game loop. No sample files, zero asset bytes.

<details>
<summary>Reference measurements from the removed bed</summary>

| | Reference | What shipped |
|---|---:|---:|
| Spectral centroid, mean | 1568 Hz | 1489 Hz |
| Centroid sd / mean | 0.25 | 0.24 |
| Low / mid / high energy | 9 / 64 / 27 % | 15 / 61 / 25 % |
| Harmonic series | odd **and** even ⇒ saw | odd and even ⇒ saw |
| Root / mode | C Mixolydian | C Mixolydian |
| Pulse | 0.33 s ≈ 8ths at 92 BPM | same |

The odd-**and**-even harmonic series is the load-bearing fact: it means
sawtooth, not square, which is why a triangle/square synth can never get near
this sound no matter how the notes are arranged.

</details>

To inspect the audio without a speaker, build the offline renderer:

```bash
zig cc -target x86_64-windows-gnu -O2 -DSND_DUMP -o snddump.exe src/main.c -lkernel32 -luser32 -lgdi32 -lwinmm
```

It writes `snd_dump.wav` — forty seconds of the music bed, long enough for a
full filter arc, with every SFX fired in sequence. That path is compiled out of
the shipping build.

## Art direction

**Dark fantasy: a natural cave system that somebody later repurposed as a
dungeon, with an old forest pressing in at the edges.** Nothing in the world is
a clean brick. Everything below is generated from a hash of the tile
coordinate, so it is stable across frames and reloads and costs no art data.

### Rock

Cave first, masonry second. Every wall tile is filled with mottled rock, then
its crest is given a ragged per-column height so no run of wall has a
ruler-straight top, and only tiles that actually face a room get worked stone
courses — the builders did not dress every surface they found. Tiles buried
inside a rock mass are darker: you are looking at the inside of a body, not a
lit face. On top of that: damp streaks down the faces, pitting, cracks in one
of four directions, moss along the wet lower lip where a face meets the floor,
the occasional root hanging through it, and rarer still a cluster of **glowing
ore or cave fungus** — which are real lights, not painted highlights, and are
older than anything anyone built here.

### Floor

Cave bed with slabs laid over it. Grain first so no part of it is ever a flat
wash — it is most of the screen, and a flat floor is what made the room read as
a grid. Which slabs are lighter is picked by hash rather than by parity,
because a strict checkerboard at this scale reads as wallpaper. Then damp
patches, pebbles catching the light, cracks, and moss creeping out of the
joints wherever the floor meets rock, which is what ties the two surfaces
together instead of leaving a hard seam.

### The forest at the edge

The outer ring of every room is not masonry at all — it is where the dungeon
stops. The band is only eight pixels deep, so depth is sold with value: each
pixel is shaded by how far it sits from the room, falling to black at the
screen edge, with canopy blobs breaking the silhouette and the treeline's inner
boundary raggedered per column so it never reads as a picture frame. Foliage
**rustles** — which pixels belong to a clump flips on its own slow timer.
Twenty-six **fireflies** drift out there on their own stretch of treeline,
tethered so they never wander into the room, each a single pixel whose colour
drifts through a warm/cold table and whose brightness pulses independently.
They are drawn after the light pass, so they glow instead of being lit.

### Light

Torches, ore, fungus, the portal, a flaring ward, the player and every bolt in
flight accumulate into a 4×4-block map that is multiplied over the finished
world before the HUD is drawn. **Masonry occludes it**, so a torch lights its
own chamber and not the one through the wall. Lights carry their own colour —
fire is warm, ore is teal, fungus is violet — as an additive tint on top of the
multiply, which is the only way a coloured light reads on dark stone. Dust
drifts through it, and a slight vignette closes the frame.

At the reveal the ambient level jumps and the torches stop mattering: the
darkness you had been navigating was never a property of the building.

### Figures

The palette carries **48 slots**, split so the world owns 0–31 and a dedicated
**character ramp** owns 32–47: four values each of robe blue, crimson, skin,
steel and hide. That split is the whole reason the cast stopped reading as part
of the masonry — before it, sixteen slots had to cover the room *and* everyone
standing in it, so every figure was three values of one hue.

One house style across the player, the enemies and the Hacker Man:

- a hood, a helm or a heavy brow, so a silhouette reads at 16 px with no face
- **one held prop breaking the outline** — a staff, a lantern, a visor. At this
  size a figure is recognised by what sticks out of it, not by its face
- light from the upper left: the lit edge takes the light value, the far edge
  drops two steps, so every figure sits in the light the room is lit by
- **eyes are the only saturated thing on a body** — which is what makes a
  creature look at you across a dark room
- no keyline in the art itself; the renderer outlines every sprite, so drawing
  one in would double it
- feet below the hem, because a robe that reaches the ground floats

The player and the Hacker Man deliberately share a build. He is not bigger than
you — he is the same shape, hooded the same way, and where your robe takes the
light his has nothing inside it but two slits. The only thing on him that is
not crimson or shadow is the lantern. It is not a lantern.

**Enemies carry their own faint light** — a beast's eyes are warm, a sentry's
visor is cold. Without it a beast crossing an unlit corner is a dark smear and
you cannot see the charge coming, which makes the room unfair rather than dark.

Three attempts at the beast came back reading as a cat, which is what a wide
symmetric head with two horns on it always is. It is lopsided now: the hump sits
back and right, the head juts forward and left, and there is no weapon in its
hands — a held blade would make it read as a soldier.

### Fittings

The ward, the gate, the socket and the exit are all the same idea: **a brass
fitting somebody installed, set into stone that was already here.** Studs, posts
and rings, because a plate that is not bolted down reads as a painted rectangle.
The exit is a well rather than a door and its glow is ore-teal — whatever is
down there is older than the people who framed it in brass. The gate's rails
hold still while the gaps sweep, so it reads as powered instead of as a moving
wall. All four are built from boxes, so they cost no art bytes and inherit the
reveal palette for free.

### Earlier passes

The 16-bit console read this replaced, still in force underneath:

- **32-entry palette**, split so sprites own colours 0–15 and the renderer owns
  16–31 for bevels, shadow, outline and UI. Tiles gained shading without
  costing sprites any of their sixteen.
- **Dark keyline** around every sprite silhouette, and a **squashed ground
  shadow** that stays put while the sprite bobs, so the bob reads as a hop.
- **Beveled masonry** lit top-left with course lines, and floor laid as
  two-tile flagstones instead of a flat wash.
- **Procedural surface texture.** A hash of the tile coordinate picks each
  block's shade, its chips and pitting, a worn hollow on one floor stone in
  eight and a hairline crack on one in thirty-two, in one of four directions.
  Stable across frames and reloads, and it costs zero bytes of tile data.
- **Torchlight.** Torches mount on any wall face a room can see, scattered by
  the same hash, each with its own flicker phase so the room never pulses as
  one body.
- **A real light map.** Lights — torches, the portal, a flaring ward, the
  player, and every bolt in flight — accumulate into a 4×4-block map that is
  multiplied over the finished world before the HUD is drawn. Masonry occludes
  it, so a torch lights its own chamber and not the one through the wall.
- **Dust** drifting up through the light, and a slight screen vignette.

At the reveal the ambient level jumps and the torches stop mattering: the
darkness you had been navigating was never a property of the building.
- **Console dialogue frames**: vertical blue gradient, bright hairline border,
  knocked-out corners, drop-shadowed type.

The reveal palette inherits all of it — the same frames become a green console
panel, the same masonry shows hex.

## Boss tuning

The final fight was tuned against a closed-loop bot that reads the screen the
way a player does — locates him, lines up, fires when he flares — with an
artificial reaction delay so the numbers mean something.

| Reaction latency | Runs | Won | Time to win |
|---|---:|---:|---|
| ~130 ms | 5 | 5 | 7.4 – 53.3 s |
| ~260 ms | 7 | 7 | 8.6 – 45.7 s |

**12 / 12**, median ~15 s. Three changes came out of that data: he holds still
during his tell (a flare you cannot answer is not a tell), his sigil pen expires
before his next call (it was deleting your only chance to respond), and the gap
between calls shrinks as he loses composure.

## Playthrough verification

The whole game is played end to end by two harnesses, both of which only write
to the key array and read back what a player could see.

The **headless** one links the real game and drives `update()` a frame at a
time — no window, no screen, deterministic. It reaches the ending in **2,069
frames (~34 seconds)** every run. The **on-screen** one drives the shipped
`.exe` through real Win32 messages and finds the player, the beast and the
Hacker Man by their silhouettes: **3 of 4 runs complete**, 65–74 seconds each.

That found one real bug. Your own sigil used to collide with you, and since you
stand half inside the tile you assert, the verb stage 1 exists to teach could
pin you in place for its full duration — roughly half the times you cast it the
way the room tells you to. Slot 0 no longer blocks its own caster. His sigils
still pen you in, which is the difference between his copy of the verb and
yours.

Update and render together cost **0.28 ms a frame** in the boss room — per-pixel
rock and floor grain, the light map, shadow casting and every particle included
— against a 16.6 ms budget. The busiest room runs 10 lights against a cap of 40.

Current size: **91,648 bytes** — 5.24% of the floppy, 1,655,912 free.
See [SIZE.md](SIZE.md).

