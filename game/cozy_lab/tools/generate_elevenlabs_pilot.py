#!/usr/bin/env python3
"""Generate the Wave 1 Pilot Audio Pack (4 Music Tracks + Hero Organic/Cyber-Occult SFX + 6 Voices).

Reads audio_manifest.json and calls ElevenLabs:
  - /v1/music                       (4 loopable 30s dark-fantasy music styles)
  - /v1/sound-generation            (12 hero organic/fracture SFX + 4 cyber-occult variants)
  - /v1/text-to-speech/{voice_id}   (6 voice lines: Ancient Hacker x4, Wizard x1, Root-Goblin x1)

The API key is loaded via generate_elevenlabs_sfx.load_key() (process env, %LOCALAPPDATA%\\1.44Floppy\\.env,
or Windows User env). Never prints or writes the key.
"""

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS_DIR))
import generate_elevenlabs_sfx as sfx_mod  # noqa: E402

AUDIO_DIR = sfx_mod.AUDIO_DIR
MANIFEST = sfx_mod.MANIFEST
MUSIC_URL = "https://api.elevenlabs.io/v1/music?output_format=mp3_44100_128"
TTS_URL = "https://api.elevenlabs.io/v1/text-to-speech/{voice_id}?output_format=mp3_44100_128"

HERO_SFX_IDS = [
    "amb_sanctuary_wind",
    "step_stone",
    "spell_bolt_cast",
    "spell_surge_cast",
    "spell_shield_up",
    "crystal_hum_near",
    "crystal_siphon_start",
    "crystal_shatter",
    "chest_open",
    "loot_legendary",
    "extract_start",
    "extract_complete",
]


def post_audio(url, key, payload, timeout=180):
    req = urllib.request.Request(
        url,
        json.dumps(payload).encode("utf-8"),
        {
            "xi-api-key": key,
            "Content-Type": "application/json",
            "Accept": "audio/mpeg",
        },
    )
    opener = urllib.request.build_opener(sfx_mod.NoRedirect)
    for attempt in range(1, 4):
        try:
            with opener.open(req, timeout=timeout) as resp:
                data = resp.read()
                ctype = resp.headers.get("Content-Type", "")
            if not data or "json" in ctype or "text" in ctype:
                raise RuntimeError(f"Expected audio, got {len(data)} bytes of {ctype or 'unknown'}")
            return data
        except urllib.error.HTTPError as err:
            if err.code == 429 and attempt < 3:
                time.sleep(5 * attempt)
                continue
            detail = err.read(600).decode("utf-8", "replace").replace(key, "<key>")
            raise RuntimeError(f"HTTP {err.code}: {detail}") from None


def check_usage(key):
    req = urllib.request.Request(
        "https://api.elevenlabs.io/v1/user/subscription",
        headers={"xi-api-key": key},
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        d = json.loads(resp.read())
    return d.get("character_count", 0), d.get("character_limit", 0)


def target_path(file_rel):
    p = (AUDIO_DIR / file_rel).resolve()
    if AUDIO_DIR.resolve() not in p.parents:
        raise ValueError(f"Path escapes audio dir: {file_rel}")
    return p


def main():
    parser = argparse.ArgumentParser(description="Generate Wave 1 Pilot Audio Pack via ElevenLabs.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--only", choices=["music", "sfx", "cyber", "voices", "all"], default="all")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    cues_by_id = {c["id"]: c for c in manifest["cues"]}
    hero_sfx = [cues_by_id[i] for i in HERO_SFX_IDS if i in cues_by_id]
    cyber_sfx = manifest.get("cyber_occult_variants", [])
    music_tracks = manifest.get("music_tracks", [])
    voice_lines = manifest.get("voice_lines", [])

    key = sfx_mod.load_key()
    if args.dry_run:
        print(f"Pilot Plan: {len(music_tracks)} music, {len(hero_sfx)} hero SFX, "
              f"{len(cyber_sfx)} cyber-occult SFX, {len(voice_lines)} voices. Key: {'found' if key else 'missing'}")
        return 0
    if not key:
        print(sfx_mod.SETUP_HINT, file=sys.stderr)
        return 2

    start_used, limit = check_usage(key)
    print(f"Account usage before run: {start_used:,} / {limit:,}")
    influence = float(manifest.get("prompt_influence", 0.45))
    generated = 0

    if args.only in ("all", "voices"):
        print("\n=== Generating 6 Character Voices (TTS) ===")
        for item in voice_lines:
            out = target_path(item["file_rel"])
            if out.exists() and not args.overwrite:
                print(f"  [skip] {out.name}")
                continue
            print(f"  [tts]  {out.name} ({item['speaker']}) ...", end=" ", flush=True)
            payload = {
                "text": item["text"],
                "model_id": item.get("model_id", "eleven_v3"),
                "voice_settings": {"stability": 0.45, "similarity_boost": 0.78},
            }
            data = post_audio(TTS_URL.format(voice_id=item["voice_id"]), key, payload, timeout=90)
            sfx_mod.save(out, data)
            generated += 1
            print(f"{len(data) / 1024:.1f} KB")

    if args.only in ("all", "sfx"):
        print(f"\n=== Generating {len(hero_sfx)} Hero Organic/Fracture SFX ===")
        for cue in hero_sfx:
            out = target_path(cue["file_rel"])
            if out.exists() and not args.overwrite:
                print(f"  [skip] {out.name}")
                continue
            print(f"  [sfx]  {out.name} ({cue['duration_sec']}s) ...", end=" ", flush=True)
            data = sfx_mod.request_sound(key, cue, influence)
            sfx_mod.save(out, data)
            generated += 1
            print(f"{len(data) / 1024:.1f} KB")

    if args.only in ("all", "cyber"):
        print(f"\n=== Generating {len(cyber_sfx)} Cyber-Occult SFX Variants ===")
        for cue in cyber_sfx:
            out = target_path(cue["file_rel"])
            if out.exists() and not args.overwrite:
                print(f"  [skip] {out.name}")
                continue
            print(f"  [cyb]  {out.name} ({cue['duration_sec']}s) ...", end=" ", flush=True)
            data = sfx_mod.request_sound(key, cue, influence)
            sfx_mod.save(out, data)
            generated += 1
            print(f"{len(data) / 1024:.1f} KB")

    if args.only in ("all", "music"):
        print(f"\n=== Generating {len(music_tracks)} Dark-Fantasy Music Loops ===")
        for track in music_tracks:
            out = target_path(track["file_rel"])
            if out.exists() and not args.overwrite:
                print(f"  [skip] {out.name}")
                continue
            ms = int(track.get("duration_ms", 30000))
            print(f"  [mus]  {out.name} ({ms / 1000:.0f}s) ...", end=" ", flush=True)
            payload = {
                "prompt": track["elevenlabs_prompt"],
                "music_length_ms": ms,
                "force_instrumental": True,
            }
            data = post_audio(MUSIC_URL, key, payload, timeout=240)
            sfx_mod.save(out, data)
            generated += 1
            print(f"{len(data) / 1024:.1f} KB")

    end_used, _ = check_usage(key)
    print(f"\nPilot complete: {generated} new files generated. Credits used this run: {end_used - start_used:,} (total {end_used:,} / {limit:,}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
