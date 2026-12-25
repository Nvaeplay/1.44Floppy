# Floppy Quest: Three Wizards vs. the Hacker Man

Indie game jam project. Primary hard constraint: the **entire standalone game** (executable + runtimes + assets + config) must fit on a standard **1.44 MB floppy disk**.

| Limit | Bytes |
|-------|------:|
| Formatted 1.44 MB floppy | **1,747,560** |

Every design, art, audio, code, and engine decision is subordinate to this number. Gameplay value per byte is the north star.

---

## Stack (engine choice)

Use **exactly one** of:

- **Godot** (strongly preferred for this jam)
- **Unity**
- **Unreal Engine**

### Engine realism under 1.44 MB

| Engine | Feasibility | Notes |
|--------|-------------|--------|
| **Godot** | Best chance | Smallest export templates among the three; 3.x often smaller than 4.x; custom/minimal builds and heavy feature stripping required. |
| **Unity** | Extremely hard | Default player is far over budget. Only viable with aggressive managed stripping, no unnecessary modules, tiny scenes, and zero fat packages. Measure early. |
| **Unreal** | Effectively impractical | Shipping runtime alone usually dwarfs the floppy. Do not pick Unreal unless the jam explicitly allows a custom ultra-minimal path and measurements prove otherwise. |

**Default recommendation:** Godot, export the leanest target that still runs standalone, and treat engine version as a size decision (prefer smaller templates when gameplay still works).

Do **not** add:

- Extra engines, launchers, or installers
- Package managers of heavy third-party plugins
- Online services, analytics, ads, or DRM
- Separate “data packs” outside the floppy budget (everything ships in the one footprint)

---

## Absolute size rules

1. **Budget is hard.** Final deliverable ≤ **1,747,560 bytes**. No “close enough.”
2. **Measure continuously.** Size-check after every meaningful change (new scene, texture, audio clip, script, plugin).
3. **Track a size budget.** Keep a running breakdown (engine runtime / code / textures / audio / levels / misc). Update it when content changes.
4. **Reject weight by default.** New features, assets, and systems must justify their bytes against gameplay value.
5. **Prefer delete over compress-last.** Removing unused code/assets beats heroic last-minute compression.
6. **One shipping configuration.** Debug symbols, editor leftovers, sample content, and unused locales never ship.
7. **Document the final byte count** in a short note (e.g. `SIZE.md` or comment in README) when packaging the jam build.

### Suggested size budget (starting targets — adjust with measurements)

These are **guidance**, not free space to fill:

| Bucket | Soft target | Rationale |
|--------|------------:|-----------|
| Engine / runtime / executable | ~1.0–1.3 MB | Dominates budget; pick and strip carefully |
| Code / scripts / logic data | ~50–150 KB | Systems must stay tiny |
| Visuals (tiles, sprites, palette, fonts) | ~100–250 KB | Shared atlas, few colors, reuse |
| Audio (optional SFX/music) | 0–150 KB | Silence or 1-bit/chiptune-style first |
| Levels / narrative text | ~20–80 KB | Procedural or compact map formats |
| **Reserve / margin** | **≥50 KB** | Always keep headroom for last fixes |

If runtime alone leaves almost nothing, **cut content and systems**, not just image quality.

---

## How Claude should work on this project

- **Size-first review:** Before implementing, ask: “What does this cost in bytes, and is there a cheaper design that plays as well?”
- **Simple systems only:** Prefer one flexible mechanic over many special cases.
- **Reusable everything:** One tileset, one character rig pattern, shared VFX frames, shared UI chrome.
- **Procedural when it saves space:** Rules and seeds beat hand-authored megabyte maps when they preserve fun.
- **No premature architecture:** Flat scripts, clear names, minimal abstraction. Beginner-readable is fine; bloat is not.
- **Edit the smallest surface** that solves the task.
- **Never invent large asset pipelines** (Spine/Aseprite export chains, addressables clouds, etc.) unless they demonstrably reduce final size.
- **When stuck between clever and small:** choose small. When stuck between pretty and readable at 8-bit scale: choose readable silhouettes.
- After packaging-related changes, state **how to rebuild** and **how to measure size** with a copy-paste command for the host OS.

### Size check (examples — adapt to engine/OS)

```bash
# Total shipping folder size in bytes (adjust path)
# PowerShell:
(Get-ChildItem -Recurse -File .\build\floppy | Measure-Object -Property Length -Sum).Sum

# Or single file:
(Get-Item .\build\game.exe).Length
```

Fail the build mentally (and in notes) if sum > **1747560**.

---

## Story & design direction

### Premise

Three young wizards hunt a figure known only as the **Hacker Man**. Unlike anyone else, he can ignore, disable, or bypass spells with strange abilities that make no sense in the accepted laws of magic.

The party believes they face forbidden **anti-magic**. The truth, revealed at the end: what the world calls “magic” is **ancient technology** left by a forgotten civilization. Centuries of myth rebranded terminals, networks, and security systems as wands, wards, and ley lines. The Hacker Man is not anti-magic — he is someone who still understands the underlying system and can **exploit** it.

### Tone

- Curious and lightly whimsical on the surface (young mage adventure)
- Quietly uncanny underneath (UI glitches, “runes” that look like hex, NPCs repeating scripted lines)
- Climactic recontextualization, not grimdark nihilism: wonder + “the world was larger than we knew”
- Humor welcome if cheap (short text, no voice acting)

### Themes (keep lightweight)

- Knowledge vs. tradition
- Tools mistaken for miracles
- Empathy for the “villain” who sees the source code of reality
- Small heroes in a system bigger than spells

### Narrative structure (size-aware)

Keep plot **short and modular** so levels/text stay small:

1. **Tutorial / Village:** Magic “just works.” Hacker Man disrupts a simple ward.
2. **Pursuit:** Two or three compact stages (library, tower, server-temple) teaching one exploit each.
3. **Confrontation:** Party’s strongest spells fail in familiar ways the player has learned to read as “hacks.”
4. **Reveal:** Environment language flips — runes → glyphs/UI, mana → power/bandwidth, familiar → process. Hacker Man’s motives clarified in a few lines (curiosity, freedom, warning), not a novel.
5. **Epilogue (optional, tiny):** One screen. Choice or coda that does not need new asset sets.

**Text budget:** Short dialogue. Prefer environmental storytelling and recurring symbols over cutscene scripts. No voice, no video.

### The three wizards (keep mechanically distinct, visually cheap)

Design them as **palette/swaps + one silhouette detail** each, not unique high-res models:

| Wizard | Fantasy role | Tech truth (reveal) | Cheap mechanical identity |
|--------|--------------|---------------------|---------------------------|
| **Aether** | Sigil / barrier mage | Permissions & firewalls | Defend, lock, redirect |
| **Spark** | Bolt / burst caster | Signals / interrupts | Fast projectile, stun “buffer” |
| **Loom** | Binder / summoner | Threads / processes | Tethers, decoys, “fork” helpers |

Playable as a **single controlled mage with AI companions**, **swappable focus**, or **one-character campaign with the others as story beats** — pick the option that costs the fewest animations and UI states. Prefer **one player character + 2 support kit abilities** over three full move sets if size demands it.

### Hacker Man

- Rarely a bullet-sponge boss; more a **presence** that rewrites room rules
- Telegraphs “exploits” with the same visual language the player later uses
- Final read: not pure evil — a system-literate outsider. Avoid huge unique boss mesh; reuse player-scale sprite with hood + glitch palette

### Worldbuilding (only what ships in-game)

- **Surface world:** soft fantasy names, crystals, academies, “ley energy”
- **Cracks:** glyphs that look like `0x`, doors with four-digit “rune locks,” NPCs stuck in loops
- **Deep layer:** same maps recolored/retinted; tiles already contain dual-read shapes (circuit-like borders on “stone”)
- Do **not** build two full art sets. **One** asset set that reads both ways with palette swap / shader-lite recolor / text change

---

## Gameplay pillars

1. **Read the system** — Rooms are small puzzles + light action; patterns matter more than stats.
2. **Spells as APIs** — Each spell has a clear, teachable effect; Hacker Man “calls” the same effects illegally.
3. **Exploit literacy** — Player learns a few verbs (overwrite, interrupt, escalate, sandbox) dressed as magic until the reveal names them honestly.
4. **Compact levels** — Dense rooms, vertical slices, teleporters; no open world, no horse travel, no multiplayer.

### Core loop (minimal)

Explore small node → observe ward/enemy rule → apply spell/exploit → gain key/flag → next node → story ping.

### Suggested mechanics (pick a thin subset — do not implement all)

Implement **only** what you can afford:

- **Top-down or side-view** action-puzzle (2D strongly preferred for size)
- **Spell slots (2–4)** with upgrades as data flags, not new art
- **Hack charges** or cooldowns shared across party to limit VFX spam
- **Enemies:** 3–5 types max, behavior via simple state machines
- **Bosses:** scripted pattern rooms reusing enemy bullets/tiles
- **Progression:** gates + bitflags in a save blob of a few dozen bytes
- **No** crafting grids, no inventory tetris, no dialogue trees with dozens of nodes

### Win / lose

- Soft-fail rooms (retry instant) to avoid lengthy death animation sets
- One ending preferred; alternate ending only if it is text/flag only

---

## Visual style (byte-conscious)

- **Resolution:** Low internal res (e.g. 160×144, 256×144, 320×180) scaled up with nearest-neighbor
- **Palette:** 4–16 colors total game-wide; UI included. Palette swaps = “new areas”
- **Sprites:** Small (8×8 / 16×16 / 32×32), shared body frames, recolor for party
- **Tiles:** One master tileset; animated tiles minimal (1–2 frames)
- **VFX:** 1-color flashes, color-cycle, screen shake, few particle sprites — not textured meshes
- **Fonts:** Tiny bitmap font; one face; limited charset if needed
- **No** photoreal textures, 4K UI, full-motion video, or unique illustrated cutscenes

### Aesthetic target

“Fantasy Game Boy / limited-color modern indie”: readable silhouettes, strong contrast, glitch moments as **palette corruption** and **tile corruption**, not HD post-processing.

---

## Audio (optional, heavily budgeted)

- Prefer **no music** or **one short loop** (chiptune / small module / tiny sequenced format)
- SFX: very short waveform blips; reuse with pitch variance in code
- **No** streamed orchestral music, no voice lines, no long ambient beds
- If audio risks the budget, **ship mute-first** with a single pickup blip

---

## Optimization playbook

### Assets

- Pack sprites into **one atlas**; delete unused frames
- Index color / limited palette formats over truecolor
- Prefer procedural animation (bob, shake, flash) over extra frames
- Compress with tools appropriate to format; verify quality at target scale
- Name and folder discipline so unused media is obvious and removable

### Code & data

- Dead-code eliminate; avoid reflection-heavy patterns that block stripping (esp. Unity)
- Prefer compact binary or tight text formats for maps (RLE, tiny DSL) over verbose JSON if JSON is large
- Cap string length; no unused localization files
- Fixed small object pools instead of heavy frameworks
- One input path, one camera mode, one screen aspect

### Engine-specific discipline

**Godot**

- Disable unused modules / features when building custom export templates if the jam allows
- Prefer 2D; avoid unused 3D, physics extras, and heavy import settings
- `release` export; no debug; strip unused classes where applicable
- Embedded scripts only as needed; watch imported `.import` leftovers — ship the export, not the project folder

**Unity**

- Managed stripping high; remove unused packages from manifest
- Disable unused player settings / engine modules
- Tiny built-in pipeline or absolute minimum rendering
- No Addressables cloud samples; no TextMeshPro heavyweight if a bitmap font suffices
- Build size report every milestone; treat “default sample assets” as poison

**Unreal**

- Only if measurements show a path under budget (unlikely)
- Maximum feature stripping, no starter content, no extra plugins
- Expect to cut scope to near-tech-demo level if forced to stay in UE

### Process

1. **Vertical slice first** under a temporary strict budget (e.g. slice ≤ 1.2 MB) so late content still fits
2. **Feature freeze** when budget is tight; only swap equal-or-smaller assets
3. **Kill list:** maintain features/assets to cut if over size
4. **Never** “optimize later” for anything that adds megabytes now

---

## Project layout (suggested)

Adapt names to the engine, but keep the idea:

```
/
  CLAUDE.md                 # This file
  SIZE.md                   # Running budget + final measurement
  README.md                 # How to build & run (short)
  game/                     # Engine project (Godot/Unity/UE)
  design/
    pitch.md                # Optional one-pager
    spell-verbs.md          # Magic/API mapping
  tools/                    # Optional size scripts only if tiny & useful
  build/                    # Export output — THIS must be ≤ 1,747,560 bytes
```

Do not commit multi-megabyte source PSDs/WAVs if they are not needed to rebuild; keep sources optional and external when possible.

---

## Content workflow (jam speed + size)

### Adding a level

1. Reuse existing tiles/enemies only
2. Encode map in the compact format already chosen
3. Add ≤ a few short strings
4. Measure `build/` size
5. If over budget, cut another room or compress text first

### Adding a spell / exploit

1. Must reuse existing projectiles/VFX or pure code effects
2. One new verb max per milestone
3. Teach it in the same room it appears (no long tutorial level)

### Adding art

1. Does a palette swap or flip suffice?
2. If new pixels are required, stay on the master sheet
3. Re-export atlas; delete orphans; measure

---

## Accessibility & feel (cheap)

- Remappable keys only if data-cheap; otherwise fixed arrows/WASD + 2 action buttons
- Screen flash as feedback is fine; provide a “reduce flash” toggle only if it is a one-line flag
- Readable text on dark backgrounds; avoid sub-pixel fonts

---

## Out of scope

- Multiplayer, MMO features, user accounts
- Cloud saves, achievements services
- DLC structure, mod support
- Cinematics pipeline, motion capture
- Photoreal 3D open world
- Engines outside Godot / Unity / Unreal
- Shipping anything that needs a separate download to play

---

## Success criteria

1. **Runnable standalone** game on target platform without editor installed  
2. **Total size ≤ 1,747,560 bytes**  
3. **Complete loop:** start → several challenges → Hacker Man confrontation → tech-as-magic reveal  
4. **Three wizards** present as characters (playable or party fiction) with distinct roles  
5. **One coherent art/audio language** that supports the double-read (magic / technology)  

---

## Placeholder identity (replace when decided)

- **Working title:** Floppy Quest (replace freely)
- **Party names:** Aether, Spark, Loom (replace freely)
- **Antagonist:** Hacker Man
- **Engine:** Godot / Unity / Unreal — **pick one early and measure a Hello-World export before content work**

---

## Mantra

> If it does not raise fun per byte, it does not ship.

Prefer a tiny, complete, memorable reveal fantasy over an unfinished large one. The floppy is the design document: **constraint is the aesthetic.**
