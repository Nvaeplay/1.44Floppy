# 1.44 Floppy — Audio Creative Direction Bible

> **Locked via `/grill-me` Creative Interview (2026-12-24).** Single source of truth for Sound Effects, Ambient Dark-Fantasy Music, Character Voices, Dev Audio Lab live controls, and ElevenLabs credit pacing.

---

## 1. Dual Sonic Identity (Live-Auditionable)

Rather than locking to a single untested mood, the game supports **live auditioning** across two complementary dark-fantasy poles that share the same cozy-to-tense extraction dynamic:

1. **Cozy-Melancholy Twilight Folklore** (*Hollow Knight* / *Outer Wilds* / *Tunic* meets dark folklore): warm lantern-lit stillness in Sanctuary pockets giving way to creeping, intimate tension inside high-loot zones, Root-Hollow, and first-person treelines.
2. **Nostalgic 90s Retro-Fantasy Dungeon Synth** (modern-fidelity 90s PC RPG / PS1 dark fantasy): moody analog synth pads, harplike arpeggios, and bowed strings that honor the `1.44 MB` floppy-disk heritage without sounding thin or lo-fi.

---

## 2. SFX & 5-Tier Crystal Texture

- **World & Foley:** Crisp, realistic nature ambience (twilight wind, flowing river, rain/mist, stone/wood/grass/water footsteps) so footsteps, goblin scurries, and skeleton patrols stay spatially legible for extraction gameplay.
- **Magic & 5-Tier Crystal Escalation:** Layered **crystalline-meets-occult** progression:
  - **Common — Miststone:** Airy, glassy, translucent quartz chime; light resonant siphon hum.
  - **Uncommon — Verdant Shard:** Warm mossy-crystal resonance with subtle organic root creak.
  - **Rare — Aetherite:** Focused, singing arcane chime with bright harmonic shimmer.
  - **Epic — Voidglass:** Deep, ominous bassy crackle, hollow glass fracture, subtle reality distortion.
  - **Legendary — Astral Heart:** Expansive cosmic cathedral chime with shimmering sub-harmonic tail.

---

## 3. ASCII & Floppy-Disk Audio Layer (Linked to `[G]` + Dev Override)

Audio reflects the visual `[G] ASCII` mode automatically by default (`Auto [G]`), with a live override inside the **Dev Audio Lab** (`Auto [G]` / `Organic` / `Fracture` / `Cyber-Occult`):

| Mode | Behavior |
|---|---|
| **Organic** (`[G] Off`) | Pure organic dark fantasy — zero digital or glitch artifacts. |
| **Fracture** (`[G] Subtle`) | Pure organic nature & footsteps; subtle crystalline-digital / tape-glitch hints **only** on ASCII seams, Voidglass crystals, Ancient Waystone portals, and the Ancient Hacker. |
| **Cyber-Occult** (`[G] Vibrant`) | Bold floppy-drive head clicks, soft modem-like static bursts, and bitcrushed arcane undertones layered onto spells, crystal fractures, portals, and UI. |

---

## 4. Ambient Music Architecture (4 Live-Switchable Styles)

All four musical styles are wired into the `Music` bus (`cozy_audio.gd`) and switchable live via the **`Tab` Dev Audio Lab** or quick **`N` hotkey**:

| Index | Style ID | Name | Musical Direction |
|---:|---|---|---|
| 0 | `sparse` | **Sparse Atmospheric** | Gentle harp plucks, slow bowed cello swells, soft dark choir pads — breathes openly so wind, river, fireflies, and enemy cues lead. |
| 1 | `melodic` | **Melodic Biome** | Distinct cozy-mystic dark folklore theme (plucked lute/harp motif, warm flute/woodwind echo, wistful twilight melody). |
| 2 | `dungeon_synth` | **Dungeon Synth** | Moody 90s fantasy analog synth pads & arpeggiated bell lead blended with dark acoustic strings and soft tape warmth. |
| 3 | `tension_silent` | **Tension / Silent** | Near-silent exploration (lets nature ambience carry the mood), bringing in low dark-fantasy cello/pulse stingers during combat and Waystone extraction. |

---

## 5. Character Voices & Dialogue Direction

- **Extraction Raids (Stylized Barks & Whispers):**
  - **Three Wizards:** Hushed arcane chants, quiet cast efforts, subtle ward incantations.
  - **Hooded Root-Goblins:** Raspy, playful scavenger chitters, muffled giggles when stealing loot, startled yelps when fleeing.
  - **Skeletons:** Dry bone rattles, hollow jaw clacks, eerie breathy lunge alerts.
- **Ancient Hacker (Full Voiced Lines — Archaic Scholar + Retro Floppy-Disk Lore):**
  - **Voice Persona:** Calm, eerie, slightly corrupted old-scholar / machine cadence — intelligent and unhurried, never cartoonishly loud.
  - **Pilot Line 1 (Archaic-Machine):** *"Sector zero-one mounted... Three little sparks wandering my parchment again."*
  - **Pilot Line 2 (1.44 MB Floppy Lore):** *"One-point-four-four megabytes of moonlight... still trying to read past the bad sectors, wizards?"*
  - **Seam Whisper 1:** *"Mind the seams, wizard."*
  - **Seam Whisper 2:** *"Every crystal you drain writes my name deeper."*

---

## 6. Dev Audio Lab UX (`Tab` + `N`)

Inside the existing `Tab` Satchel & Audio overlay, a compact **Dev Audio Lab** strip exposes:
- **Music Style (`[N]`):** `Sparse` | `Melodic` | `Dungeon Synth` | `Tension/Silent`
- **ASCII Audio Mode:** `Auto [G]` | `Organic` | `Fracture` | `Cyber-Occult`
- **Voice Audition (`[Voice Test]`):** Cycles and plays the Ancient Hacker intros, seam whispers, wizard chant, and Root-Goblin chitters on demand.

---

## 7. ElevenLabs Budget Pacing (`40,000–50,000` Credit Guardrail)

Scoped API key: **`1.44Floppy Audio`** (Sound Effects, Music Generation, Text-to-Speech, Voices, Voice Generation, Models, User).

| Wave | Scope | Est. Credits |
|---|---|---:|
| **Wave 1 — Pilot Pack (Now)** | 4 loopable music previews (one per style) + ~15 hero SFX (organic/fracture & cyber-occult comparison pairs) + 2 Ancient Hacker intros + 2 seam whispers + wizard chant + goblin chitters | **~4,000–5,500 cr** |
| **Wave 2 — Full SFX Pass** | Remaining cues from `audio_manifest.json` tuned to the winning texture & ASCII audio balance | ~5,500 cr |
| **Wave 3 — Biome Music Suite** | Full-length seamless biome loops in your favorite style(s) | ~10,000–15,000 cr |
| **Wave 4 — Full Story & Trio Voices** | Extended Three Wizards & Ancient Hacker single-player/trio lines | ~10,000–15,000 cr |
| **Reserve** | Re-rolls & polish | ~10,000+ cr |
