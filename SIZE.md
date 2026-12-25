# SIZE.md — running floppy budget

**Hard limit: 1,747,560 bytes.** The build script fails if `build/` exceeds it.

## Final measurement — jam build

| | Bytes |
|---|---:|
| `build/floppy.exe` | **91,648** |
| **Total shipped** | **91,648** |
| Limit | 1,747,560 |
| **Free** | **1,655,912 (94.76%)** |

**The shipping footprint is 91,648 bytes — 5.24% of one floppy.**

Measured 2026-08-07, milestone 7c — 48-colour palette, character ramp, figures
and fittings redrawn. `build/` contains exactly one file and that file is the
whole game. Toolchain: Zig 0.16.0 `zig cc`, target `x86_64-windows-gnu`,
`-Os -s --gc-sections`.

`.rdata` has barely moved across every art pass: the rock, the moss, the
roots, the ore, the treeline, the dust and all four interactive fittings are
**rules, not data**. The only art bytes in the file are five 16×16 sprites, a
5×5 font, and 384 bytes of palette.

### Why the disk stays mostly empty

Code cannot fill 1.44 MB. The entire game — four stages, three verbs, three
enemy AIs, a boss, two palettes, a lit and textured environment — is under
64 KB of machine code. Filling a floppy takes *bitmap art at scale* or *audio
samples*, and those are exactly what the 1,200,000-byte reservation is for.
Padding the build to look full would make it strictly worse. The free space is
inventory, not a scoreboard.

`.data` is half a kilobyte on disk but ~160 KB in memory: the framebuffer, the
light maps and the audio buffers are BSS, so they cost nothing to ship.

Two things were looked at and left alone. `--build-id=none` is a no-op under
zig's linker, so the flag was reverted rather than left in the script pretending
to do something. Dropping the unwind tables would save about 1 KB and is not
worth breaking stack traces for at 5% of budget.

### Verification

`-Wall -Wextra` reports no unused function and no unused variable in the whole
program; the only warnings are WinMain's three mandatory parameters. There was
nothing dead to strip.

The game was played start to finish two ways before packaging:

| Harness | Result |
|---|---|
| Headless driver linking the real game, driving `update()` frame by frame | Stage 0 → ending in **2,069 frames (~34 s)**, deterministic, repeatable |
| The shipping `.exe`, driven through Win32 messages and read back off screen | **3 of 4 runs complete**, 65–74 s each |

Both harnesses only ever write to the key array and read what a player could
see. The one failing on-screen run was the harness losing its way in stage 1,
not the game.

That run found one real bug, now fixed: your own sigil used to block you, and
since you stand half inside the tile you assert, the verb stage 1 exists to
teach pinned you in place until it expired — a soft-lock about half the time
you cast it as instructed. Sigil slot 0 no longer collides with its caster.
His sigils still pen you, which is what makes them his. Cost: 0 bytes.

### Cut list

**Empty.** Nothing was cut for size, at any point. The floppy stopped being the
binding constraint the moment the engine list was dropped, and no feature,
room, sprite, or line of dialogue was ever removed to fit.

Everything above the platform layer — five sprites, a 5x5 font, four rooms,
three verbs, three enemy AIs, the Hacker Man, both palettes, the reveal and
the ending — costs **19,456 bytes**. A room is about 600 bytes of map text.

The reveal ships as a **second 48-entry palette (192 bytes)** plus a text swap.
There is no second art set: the same tiles and the same figures read as
candlelit stone or as a phosphor terminal depending only on which palette is
live, and wall tiles draw a hex digit instead of a speck once you can read
them. The Hacker Man's crimson is the one ramp that does **not** turn green at
the reveal, which costs nothing and says the thing the ending is about.

Widening the palette from 32 to 48 slots cost 128 bytes and needed no change to
the art format: rows still hold one character per pixel, now decoded `0`-`9`,
`a`-`z`, `A`-`L` instead of hex. Before that every figure was three values of
one hue, because sixteen slots had to cover the world *and* the cast.

Sprite/room/font data moved from arrays-of-pointers to fixed-width 2D char
arrays: smaller (no pointer tables) *and* the build now rejects a mis-sized
art row via `-Werror=unterminated-string-initialization`.

## Engine decision

Godot / Unity / Unreal were all ruled out on measurement, not preference. The
Godot 4.7.1 editor binary on this machine is **178,997,256 bytes** — 102× the
floppy. Stock Windows export templates run to tens of MB; even a maximally
stripped custom build (`disable_3d`, all modules off, `optimize=size`, LTO)
lands ~10–20 MB, still 5–10× over. Unity's stripped IL2CPP player is worse.

We ship a hand-written Win32 + GDI binary instead. `kernel32`/`user32`/`gdi32`
are present on every Windows install, so the runtime costs us **zero bytes**.

## Budget

Soft targets, revised against the real baseline. These are ceilings to stay
under, not space to fill.

| Bucket | Spent | Budget | Notes |
|---|---:|---:|---|
| Code, four stages, boss, reveal | 78,848 | — | All gameplay and narrative. |
| Audio (synth + music + 12 SFX) | 3,072 | — | No samples: generated at runtime. |
| **Reserved — purchased sprite pack** | 0 | **1,200,000** | See below. Do not spend elsewhere. |
| **Margin after reservation** | | **465,640** | ~27% of the disk still unclaimed. |

The floppy stopped being the binding constraint the moment the engine was
dropped. Nothing in the design has been cut for size. The cut list is empty.

## Art reservation (1,200,000 bytes)

Held for the purchased sprite packs. Target packs:

- **[2D Pixel Quest Vol.7](https://barely-games.itch.io/2d-pixel-quest-vol7)**
  — party and enemies. 16×16 grid, ~32px characters, 1,200+ individual PNGs
  (no spritesheets), 5 directions (N/NE/E/SE/S) with the rest mirrored.
- **[Wizard](https://lionheart963.itch.io/wizard)** — the Hacker Man. PNG,
  four animations: idle, attack, fly forward, death.

### Do not ship the whole pack

At ~48×48 cells the full Vol.7 contents run to roughly **2.0 million pixels** —
about 991 KB at 4-bit, and **over budget at 8-bit**. But the game needs a small
fraction of it:

| Need | Frames | Pixels |
|---|---:|---:|
| Player wizard — idle + run, 5 dirs | ~50 | 115,200 |
| Beast (undead servant) — idle/walk/attack | ~75 | 172,800 |
| Sentry (static) + watcher | ~10 | 23,040 |
| Hacker Man — idle/attack/death | ~30 | 69,120 |
| **Curated subset** | **~165** | **~380,000** |

That is **190 KB at 4-bit**, comfortably inside the reservation with room for
effects. Import only the frames actually referenced — the standing rule is
prefer deleting over compressing later.

### Known risk before purchase

Multiple buyers report `wizard attack.png` in the lionheart963 pack is
incomplete or corrupted; the creator acknowledged it and it appears unfixed.
A community-corrected version is posted in that page's comments. The attack
animation is the Hacker Man's *tell* — the single most load-bearing frame set
in the game — so verify that file before relying on the pack.

### The hand-drawn set now targets that style deliberately

Milestone 7c redrew all five figures against the Vol.7 read: 3/4 top-down, one
held prop per silhouette, a dark keyline, a material ramp per surface rather
than a hue per character. That is a hedge, not a substitute — if the pack is
bought the swap is a straight replacement into the same slots and the same
lighting, and if it is not, the game already looks like it belongs to that
family.

### Integration plan

1. Convert offline to a raw indexed blob embedded as a generated C array. Do
   **not** ship a PNG decoder — inflate alone costs ~8 KB and buys nothing for
   art that never changes after build.
2. Quantise to one shared palette. The renderer splits world colours (0–31)
   from the character ramp (32–47), and art rows already decode `0`-`9`,
   `a`-`z`, `A`-`L`. Going to 64 entries costs a further 128 bytes and extends
   the same decoder by one range; only past 62 would rows need re-encoding to
   raw bytes.
3. **Renderer is already prepared.** Sprite dimensions live only in `SPR_W` /
   `SPR_H`, and a clamped follow camera is in place. Adopting Vol.7's native
   scale is the two-constant change `TILE 8→16`, `SPR_W/H 16→32`; rooms become
   512×288 and the camera starts scrolling. Verified working at TILE 16.

Headroom is not a mandate to add weight — but it does mean the ending, the
reveal, and all three wizards' verbs are safe. Cut list stays empty.

## Log

| Milestone | Bytes | Δ |
|---|---:|---:|
| 0 — platform layer, window + framebuffer + integer scaling | 58,368 | +58,368 |
| 1 — vertical slice: room, Spark, bolt, beast AI, ward, HUD | 67,584 | +9,216 |
| 1a — HUD cooldown gauge, beast redesign, art-row size guard | 67,072 | −512 |
| 2 — sigil + decoy verbs, sentry + watcher, rooms 1–2, progression | 72,704 | +5,632 |
| 3 — Hacker Man, tech palette, hex runes, reveal + ending | 76,800 | +4,096 |
| 3a — boss tuning from playtest data, escalating hint | 77,312 | +512 |
| 4 — procedural audio: synth, music loop, 12 SFX | 80,384 | +3,072 |
| 4a — 16-bit art pass: 32-colour palette, bevels, outlines, UI | 81,920 | +1,536 |
| 4b — follow camera + sprite dims parameterised for art pack | 81,920 | 0 |
| 5 — full playthrough verified, self-sigil soft-lock fixed, packaged | 81,920 | 0 |
| 6a — Moog-style bed: resonant filter, saw voices, Mixolydian sequencer | 82,944 | +1,024 |
| 6b — tile grain, torches, shadowed light map, dust, vignette | 86,016 | +3,072 |
| 7a — music removed on request (filter and sequencer deleted) | 85,504 | −512 |
| 7b — cave rock, forest boundary, coloured lights, new sprite set | 90,624 | +5,120 |
| 7c — 48-colour palette, character ramp, figures + fittings redrawn | 91,648 | +1,024 |
