#!/usr/bin/env python3
"""Generates the Wave 2 gameplay sounds and biome ambiences with ElevenLabs.

    python game/cozy_lab/tools/generate_wave2_sfx.py --dry-run
    python game/cozy_lab/tools/generate_wave2_sfx.py
    python game/cozy_lab/tools/generate_wave2_sfx.py --id sfx_coin_trade --overwrite

CUES below is the source of truth. Each run writes it to generated_wave2/manifest_wave2_sfx.json,
in the cue format of audio_manifest.json. Files that already exist are skipped. The API key comes
from generate_elevenlabs_sfx.load_key() and is never printed or written.
"""

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import generate_elevenlabs_sfx as sfx_mod  # noqa: E402
from generate_elevenlabs_pilot import check_usage  # noqa: E402

WAVE_DIR = sfx_mod.AUDIO_DIR / "generated_wave2"
FRAGMENT = WAVE_DIR / "manifest_wave2_sfx.json"
PROMPT_INFLUENCE = 0.45
WORKERS = 3  # small enough for the concurrency limit of most plans; a 429 is tried again

DRY = "clean isolated game sound effect, no music, no voices"
AMB = "no music, no voices"

# id, category, bus, spatial, base_db, pitch_jitter, max_distance, seconds, prompt
CUES = [
    ("sfx_phase_blink", "magic", "SFX", True, -10, 0.04, 24, 1.5,
     f"Crisp arcane teleport, fast airy whoosh snapping into a bright glassy chime pop, {DRY}"),
    ("sfx_aether_snare", "magic", "SFX", True, -9, 0.04, 26, 2.0,
     f"Crystalline rune tether snapping shut, sharp glass-like clasp then a resonant magical hum, {DRY}"),
    ("sfx_starlight_nova", "magic", "SFX", True, -6, 0.03, 36, 2.5,
     f"Radiant arcane starburst, expanding magical shockwave with a warm shimmering harmonic tail, {DRY}"),
    ("sfx_staff_thrust_hit", "magic", "SFX", True, -8, 0.06, 24, 1.2,
     f"Wooden wizard staff thrust hitting a target, solid arcane thump with a crisp magical spark, {DRY}"),
    ("sfx_forbidden_scroll_cast", "magic", "SFX", True, -7, 0.02, 32, 2.5,
     f"Old parchment scroll unrolling rapidly into a deep ancient mystical chime surge, {DRY}"),
    ("sfx_safe_pocket_lock", "loot", "UI", False, -14, 0.02, 0, 1.5,
     f"Soft golden magical chime ringing out warmly right after a small leather pouch snaps shut, {DRY}"),
    ("sfx_cauldron_brew", "loot", "SFX", True, -10, 0.03, 16, 2.5,
     f"Cozy alchemy cauldron bubbling and boiling up, thick liquid bubbles with a sparkling magical shimmer, {DRY}"),
    ("sfx_tailor_stitch_upgrade", "loot", "UI", False, -13, 0.02, 0, 2.0,
     f"Brisk leather stitching, thread pulled tight, a brass buckle click, then a warm celebratory chime, {DRY}"),
    ("sfx_lectern_spell_unlock", "loot", "UI", False, -11, 0.01, 0, 2.5,
     "Heavy ancient grimoire page turning, blooming into a triumphant celestial chord, "
     "isolated game sound effect, no voices"),
    ("sfx_coin_trade", "loot", "UI", False, -14, 0.04, 0, 1.2,
     f"Small pouch of medieval gold coins clinking down on a wooden shop counter, close and crisp, {DRY}"),
    ("sfx_forage_herb_pick", "loot", "SFX", True, -12, 0.08, 14, 1.2,
     f"Crisp rustle of leaves and the delicate pluck of a herb stem, with a subtle magical sparkle, {DRY}"),
    ("sfx_goblin_backpack_tug", "magic", "SFX", True, -10, 0.07, 16, 1.5,
     f"Frantic tugging at a leather satchel, straps creaking, jingling gear, sneaky quick rustle, {DRY}"),
    ("sfx_goblin_burrow_stash", "magic", "SFX", True, -11, 0.06, 18, 2.0,
     f"Rummaging in an earthy root burrow, dirt and roots shifting, small hidden trinkets rattling, {DRY}"),
    ("sfx_warden_alarm_bell", "magic", "SFX", True, -6, 0.02, 42, 2.5,
     f"Large iron warning bell struck once in a gothic stone citadel, resonant toll with metallic echo, {DRY}"),
    ("sfx_ascii_glitch_seam", "magic", "SFX", True, -12, 0.04, 20, 2.0,
     f"Eerie magical crystal crackle morphing into a subtle vintage floppy disk drive seek flutter, {DRY}"),
    ("amb_cavern_drips", "environment", "Ambience", False, -18, 0, 0, 10,
     "Seamless ambience of an echoing underground amethyst cavern, slow sparse water droplets, "
     f"deep gentle crystal resonance, calm and spacious, {AMB}"),
    ("amb_emerald_fen_night", "environment", "Ambience", False, -8, 0, 0, 10,
     "Seamless cozy wetland marsh ambience at night, soft tree frogs, gentle water ripples, "
     f"light twilight breeze through reeds, {AMB}"),
    ("amb_hearth_crackle_cozy", "environment", "Ambience", True, -16, 0, 14, 10,
     "Seamless warm stone hearth fire crackling softly, gentle embers and small wood pops, "
     f"cozy and calm, {AMB}"),
]


def manifest_cues():
    return [{
        "id": cue_id, "category": category, "bus": bus, "spatial": spatial,
        "loop": cue_id.startswith("amb_"), "variations": 1, "base_db": base_db,
        "pitch_jitter": jitter, "max_distance": distance, "duration_sec": seconds,
        "elevenlabs_prompt": prompt, "file_rel": f"generated_wave2/sfx/{cue_id}.mp3",
    } for cue_id, category, bus, spatial, base_db, jitter, distance, seconds, prompt in CUES]


def write_fragment(cues):
    fragment = {
        "version": 1,
        "wave": 2,
        "notes": "Wave 2 fragment in the cue format of audio_manifest.json. file_rel is relative to "
                 "assets/audio. Written by tools/generate_wave2_sfx.py; edit the cues there.",
        "prompt_influence": PROMPT_INFLUENCE,
        "cues": cues,
    }
    text = json.dumps(fragment, indent=2, ensure_ascii=False) + "\n"
    sfx_mod.save(FRAGMENT, text.encode("utf-8"))


def generate(key, cue, path):
    sound = sfx_mod.request_sound(key, cue, PROMPT_INFLUENCE)
    sfx_mod.save(path, sound)
    return len(sound)


def main():
    cues = manifest_cues()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="show the plan, send nothing")
    parser.add_argument("--id", action="append", choices=[c["id"] for c in cues], metavar="ID",
                        help="only this cue; can be repeated")
    parser.add_argument("--overwrite", action="store_true", help="replace files that already exist")
    args = parser.parse_args()

    jobs = []
    for cue in cues:
        path = sfx_mod.takes_of(cue)[0]
        if (not args.id or cue["id"] in args.id) and (args.overwrite or not path.exists()):
            jobs.append((cue, path))
    seconds = sum(sfx_mod.seconds_of(cue) for cue, _ in jobs)
    print(f"{len(jobs)} of {len(cues)} files to generate, {seconds:.1f} s, "
          f"about {seconds * sfx_mod.CREDITS_PER_SECOND:.0f} credits")
    if args.dry_run:
        for cue, path in jobs:
            print(f"  {path.name} ({cue['duration_sec']} s)")
        return 0

    write_fragment(cues)
    if not jobs:
        return 0
    key = sfx_mod.load_key()
    if not key:
        print(sfx_mod.SETUP_HINT, file=sys.stderr)
        return 2

    before, limit = check_usage(key)
    print(f"Credits used before: {before:,} / {limit:,}")
    failed = 0
    with ThreadPoolExecutor(WORKERS) as pool:
        running = {pool.submit(generate, key, cue, path): path.name for cue, path in jobs}
        for job in as_completed(running):
            try:
                print(f"  {running[job]}: {job.result() / 1024:.1f} KB", flush=True)
            except (OSError, RuntimeError) as error:
                failed += 1
                print(f"  {running[job]}: failed, {error}", file=sys.stderr, flush=True)
    after, _ = check_usage(key)
    print(f"Credits used after: {after:,} / {limit:,} ({after - before:,} during this run, "
          "counting anything else on the account)")
    print(f"{len(jobs) - failed} generated, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
