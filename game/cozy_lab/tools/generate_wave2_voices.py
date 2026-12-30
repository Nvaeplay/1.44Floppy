#!/usr/bin/env python3
"""Generate the Wave 2 lore voices and character barks with ElevenLabs text-to-speech.

    python game/cozy_lab/tools/generate_wave2_voices.py --dry-run
    python game/cozy_lab/tools/generate_wave2_voices.py
    python game/cozy_lab/tools/generate_wave2_voices.py --id voice_goblin_king_01 --overwrite

Writes assets/audio/generated_wave2/voices/*.mp3 and manifest_wave2_voices.json next to it.
Files that already exist are kept unless --overwrite is given. The API key comes only from
generate_elevenlabs_sfx.load_key() and is never printed or written.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import generate_elevenlabs_pilot as pilot  # noqa: E402
import generate_elevenlabs_sfx as sfx_mod  # noqa: E402

WAVE_DIR = sfx_mod.AUDIO_DIR / "generated_wave2"
MANIFEST = WAVE_DIR / "manifest_wave2_voices.json"
MODEL_ID = "eleven_v3"
BITRATE = 128_000  # constant, from output_format=mp3_44100_128 in pilot.TTS_URL

# character: (speaker, voice_id, voice name, base_db, eleven_v3 delivery tags)
CAST = {
    "hacker": ("The Hacker Man", "pqHfZKP75CvOlQylNhV4", "Bill", -6, "[whispers, eerie, slow]"),
    "scholar": ("Scholar Wizard", "JBFqnCBsd6RMkjVDRZzb", "George", -7, "[warm, quietly confident]"),
    "herbalist": ("Herbalist Wizard", "pFZP5JQG7iQjIQuC4Bku", "Lily", -7, "[gentle, warm, fond]"),
    "astromancer": ("Astromancer Wizard", "onwK4e9ZLuTAKqWW03F9", "Daniel", -7, "[hushed, full of wonder]"),
    "tailor": ("Sanctuary Tailor", "XrExE9yKIg1WjnnlVkGX", "Matilda", -7, "[cheerful, motherly, cozy]"),
    "oracle_warden": ("Oracle Warden", "nPczCjzI2devNBz1zQrb", "Brian", -7, "[solemn, stern, low voice]"),
    "goblin_king": ("Goblin King Rattlebag", "N2lVS1w4EtoT3dr4eOWO", "Callum", -7,
                    "[raspy, gleeful, pompous]"),
}

LINES = [
    ("voice_hacker_sector_01", "hacker", "Hacker: Sector Zero",
     "Sector zero is drifting, little wizards... your whole valley fits on a single thin disk."),
    ("voice_hacker_sector_02", "hacker", "Hacker: Write-Protect",
     "You stitch your world with lantern light, yet the write-protect tab is already broken."),
    ("voice_hacker_sector_03", "hacker", "Hacker: Partition",
     "Every crystal you siphon leaves a quiet hole in the partition."),
    ("voice_hacker_sector_04", "hacker", "Hacker: Monolith",
     "Come to the monolith when you are brave enough to read your own source."),
    ("voice_wizard_scholar_01", "scholar", "Scholar: Safe Pocket",
     "Safe pocket sealed — let the thieves try their luck now."),
    ("voice_wizard_scholar_02", "scholar", "Scholar: Waystone",
     "The Waystone hums steady... hold fast, we're bringing this home."),
    ("voice_wizard_herbalist_01", "herbalist", "Herbalist: Cauldron",
     "Fresh silverleaf and twilight caps — the cauldron will sing tonight."),
    ("voice_wizard_herbalist_02", "herbalist", "Herbalist: Moss",
     "The moss remembers paths even the Oracles forgot."),
    ("voice_wizard_astromancer_01", "astromancer", "Astromancer: Bastion",
     "Look past the Bastion spires — the stars are blinking out of sequence."),
    ("voice_wizard_astromancer_02", "astromancer", "Astromancer: Crescent",
     "By crescent and compass, no phantom rewrites our sky."),
    ("voice_tailor_welcome", "tailor", "Tailor: Welcome",
     "Back from the mist, friend? Set your satchel by the hearth and let's mend those straps."),
    ("voice_oracle_warden_halt", "oracle_warden", "Oracle Warden: Halt",
     "Step lightly, traveler. The Restricted Vault answers only to Trusted hands."),
    ("voice_goblin_king_01", "goblin_king", "Goblin King: Shiny",
     "Shiny shutters! Pretty wizard bags! Bring them all to King Rattlebag's burrow!"),
    ("voice_goblin_king_02", "goblin_king", "Goblin King: Nibbled",
     "Heheheh — drop the crystal, tall-hat, and nobody gets nibbled!"),
]


def entry(line):
    cue_id, character, label, subtitle = line
    speaker, voice_id, voice_name, base_db, tags = CAST[character]
    return {
        "id": cue_id,
        "label": label,
        "speaker": speaker,
        "character": character,
        "voice_id": voice_id,
        "voice_name": voice_name,
        "model_id": MODEL_ID,
        "bus": "SFX",
        "base_db": base_db,
        "text": f"{tags} {subtitle}",  # what the API gets, as in audio_manifest.json
        "subtitle": subtitle,          # what the player reads
        "file_rel": f"generated_wave2/voices/{cue_id}.mp3",
    }


def is_mp3(data):
    return len(data) > 4000 and (data[:3] == b"ID3" or (data[0] == 0xFF and data[1] & 0xE0 == 0xE0))


def write_manifest(entries):
    done = []
    for item in entries:
        path = sfx_mod.AUDIO_DIR / item["file_rel"]
        if path.is_file() and is_mp3(path.read_bytes()):
            size = path.stat().st_size
            done.append({**item, "bytes": size, "duration_sec": round(size * 8 / BITRATE, 2)})
    text = json.dumps({"wave": 2, "pack": "voices", "voice_lines": done}, indent=2, ensure_ascii=False)
    sfx_mod.save(MANIFEST, (text + "\n").encode("utf-8"))
    return len(done)


def main():
    parser = argparse.ArgumentParser(description="Generate the Wave 2 voice pack with ElevenLabs.")
    parser.add_argument("--dry-run", action="store_true", help="show the plan without calling the API")
    parser.add_argument("--id", choices=[line[0] for line in LINES], metavar="ID", help="only this line")
    parser.add_argument("--overwrite", action="store_true", help="replace files that already exist")
    args = parser.parse_args()

    entries = [entry(line) for line in LINES]
    jobs = [e for e in entries if args.id in (None, e["id"])
            and (args.overwrite or not (sfx_mod.AUDIO_DIR / e["file_rel"]).exists())]
    print(f"{len(entries)} lines, {len(jobs)} to generate, {sum(len(e['text']) for e in jobs)} characters")
    if args.dry_run:
        for item in jobs:
            print(f"  {item['id']:<30}{item['voice_name']:<9}{item['text']}")
        return 0

    failed = False
    if jobs:
        key = sfx_mod.load_key()
        if not key:
            print(sfx_mod.SETUP_HINT, file=sys.stderr)
            return 2
        before, limit = pilot.check_usage(key)
        print(f"Credits used before: {before:,} / {limit:,}")
        for item in jobs:
            payload = {
                "text": item["text"],
                "model_id": item["model_id"],
                "voice_settings": {"stability": 0.45, "similarity_boost": 0.78},
            }
            try:
                data = pilot.post_audio(pilot.TTS_URL.format(voice_id=item["voice_id"]), key, payload, timeout=90)
                if not is_mp3(data):
                    raise RuntimeError(f"not an MP3 ({len(data)} bytes)")
                sfx_mod.save(sfx_mod.AUDIO_DIR / item["file_rel"], data)
            except (OSError, RuntimeError) as error:
                print(f"  {item['id']}: failed: {error}", file=sys.stderr)
                failed = True
                break
            print(f"  {item['id']}.mp3  {len(data) / 1024:.1f} KB")
        after, _ = pilot.check_usage(key)
        print(f"Credits used after: {after:,} / {limit:,} (+{after - before:,}, whole account)")

    print(f"{write_manifest(entries)} of {len(entries)} lines in {MANIFEST.name}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
