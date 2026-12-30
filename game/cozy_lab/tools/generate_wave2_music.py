#!/usr/bin/env python3
"""Generate the Wave 2 cozy dark-fantasy music pack (5 instrumental 30 s tracks) via ElevenLabs /v1/music.

Writes assets/audio/generated_wave2/music/*.mp3 and assets/audio/generated_wave2/manifest_wave2_music.json.
Never touches the Wave 1 generated/ folder or audio_manifest.json.

The API key comes from generate_elevenlabs_sfx.load_key() and is never printed or written.

    python tools/generate_wave2_music.py --dry-run      # show the plan, no API calls
    python tools/generate_wave2_music.py                # generate the missing tracks
    python tools/generate_wave2_music.py --verify       # re-check files and rewrite the manifest only
    python tools/generate_wave2_music.py --only music_goblin_chase --overwrite
"""

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import generate_elevenlabs_sfx as sfx_mod  # noqa: E402
from generate_elevenlabs_pilot import MUSIC_URL, check_usage  # noqa: E402

WAVE2_DIR = sfx_mod.AUDIO_DIR / "generated_wave2"
MUSIC_DIR = WAVE2_DIR / "music"
MANIFEST = WAVE2_DIR / "manifest_wave2_music.json"
DURATION_MS = 30000
MIN_BYTES = 100 * 1024
LOOP = ("steady seamless loop with consistent energy from the first bar to the last, "
        "no intro, no fade-out, no big ending, instrumental only")

TRACKS = [
    {
        "id": "music_sanctuary_hearth",
        "label": "Sanctuary Hearth",
        "name": "Sanctuary Hearth",
        "use": "Moonlit Sanctuary hub",
        "base_db": -14,
        "prompt": "Cozy moonlit sanctuary hub theme for a dark fantasy game, warm plucked lute melody, "
                  "gentle Celtic harp, soft bowed cello, twinkling celesta, calm fireside folklore, "
                  "tender, safe and slightly wistful, slow tempo, intimate acoustic recording, ",
    },
    {
        "id": "music_citadel_library",
        "label": "Citadel Library",
        "name": "Oracle's Bastion Grand Library",
        "use": "Oracle's Bastion Grand Library",
        "base_db": -14,
        "prompt": "Mysterious Gothic grand library theme for a dark fantasy game, delicate harpsichord "
                  "figures, hushed bowed strings in a cathedral space, soft glass harmonica, scholarly "
                  "twilight wonder, quiet, curious and candlelit, slow tempo, ",
    },
    {
        "id": "music_emerald_fen",
        "label": "Emerald Fen",
        "name": "Emerald Fen & Briarwood",
        "use": "Emerald Fen and Briarwood exploration",
        "base_db": -14,
        "prompt": "Nocturnal enchanted marsh and forest exploration theme for a cozy dark fantasy game, "
                  "breathy wooden flute, gentle kalimba pattern, misty warm synth pad, mysterious "
                  "woodland folklore, spacious and softly glowing, slow tempo, ",
    },
    {
        "id": "music_goblin_chase",
        "label": "Goblin Chase",
        "name": "Goblin Hollow Heist & Chase",
        "use": "Goblin Hollow heist and chase",
        "base_db": -14,
        "prompt": "Playful urgent goblin heist and chase theme for a dark fantasy game, nimble pizzicato "
                  "strings, mischievous bassoon melody, light tribal wooden percussion, lively sneaky "
                  "caper energy, fast tempo, minor key, ",
    },
    {
        "id": "music_hacker_sector_zero",
        "label": "Sector Zero",
        "name": "Ancient Hacker / Sector Zero",
        "use": "Ancient Hacker and Sector-Zero anomaly",
        "base_db": -15,
        "prompt": "Moody atmospheric medieval dungeon synth for a cozy eerie dark fantasy game, warm "
                  "analog pads, subtle retro magnetic-pulse arpeggios, crystalline chime harmonics, "
                  "ancient machine mystery, restrained and quiet, no drums, no EDM, slow tempo, ",
    },
]
for _track in TRACKS:
    _track["prompt"] += LOOP


class QuotaExceeded(RuntimeError):
    pass


def compose(key, prompt):
    """Return (mp3 bytes, credits the API reports for this request or None).

    Only a 429 is retried: a timed-out request may already have been billed.
    """
    payload = {"prompt": prompt, "music_length_ms": DURATION_MS, "force_instrumental": True}
    req = urllib.request.Request(
        MUSIC_URL,
        json.dumps(payload).encode("utf-8"),
        {"xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg"},
    )
    opener = urllib.request.build_opener(sfx_mod.NoRedirect)
    for attempt in range(1, 5):
        try:
            with opener.open(req, timeout=300) as resp:
                data = resp.read()
                ctype = resp.headers.get("Content-Type", "")
                cost = resp.headers.get("character-cost", "")
            if not data or "json" in ctype or "text" in ctype:
                raise RuntimeError(f"expected audio, got {len(data)} bytes of {ctype or 'unknown'}")
            return data, int(cost) if cost.isdigit() else None
        except urllib.error.HTTPError as err:
            detail = err.read(600).decode("utf-8", "replace").replace(key, "<key>")
            if "quota" in detail.lower() or err.code == 402:
                raise QuotaExceeded(f"HTTP {err.code}: {detail}") from None
            if err.code == 429 and attempt < 4:
                time.sleep(8 * attempt)
                continue
            raise RuntimeError(f"HTTP {err.code}: {detail}") from None


V1_L3_KBPS = [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320]
V2_L3_KBPS = [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160]
RATES = {3: [44100, 48000, 32000], 2: [22050, 24000, 16000], 0: [11025, 12000, 8000]}


def inspect_mp3(data):
    """Walk every MPEG Layer III frame. Raises ValueError if this is not an intact MP3."""
    pos, tag = 0, "MPEG"
    if data[:3] == b"ID3":
        tag = "ID3"
        size = 0
        for byte in data[6:10]:
            size = size << 7 | byte & 0x7F
        pos = 10 + size
    frames, seconds, rate, first = 0, 0.0, 0, pos
    while pos + 4 <= len(data):
        head = int.from_bytes(data[pos:pos + 4], "big")
        version, layer = head >> 19 & 3, head >> 17 & 3
        br, sr = head >> 12 & 15, head >> 10 & 3
        if head >> 21 != 0x7FF or version == 1 or layer != 1 or br in (0, 15) or sr == 3:
            break
        rate = RATES[version][sr]
        kbps = (V1_L3_KBPS if version == 3 else V2_L3_KBPS)[br]
        samples = 1152 if version == 3 else 576
        pos += samples // 8 * kbps * 1000 // rate + (head >> 9 & 1)
        frames += 1
        seconds += samples / rate
    trailing = len(data) - pos
    if not frames:
        raise ValueError("no MPEG audio frames")
    if trailing > 128 + 4096:  # allow an ID3v1/APE tag
        raise ValueError(f"MPEG stream breaks off with {trailing} bytes left")
    return {
        "header": tag,
        "duration_sec": round(seconds, 2),
        "sample_rate": rate,
        "bitrate_kbps": round((min(pos, len(data)) - first) * 8 / seconds / 1000),
    }


def load_credits():
    try:
        old = json.loads(MANIFEST.read_text(encoding="utf-8"))
        return {t["id"]: t.get("credits_used") for t in old["music_tracks"]}
    except (OSError, ValueError, KeyError):
        return {}


def write_manifest(credits, errors):
    """Check every file on disk and write the manifest. Returns the number of good tracks."""
    entries, good = [], 0
    for track in TRACKS:
        path = MUSIC_DIR / f"{track['id']}.mp3"
        entry = {
            "id": track["id"],
            "label": track["label"],
            "name": track["name"],
            "use": track["use"],
            "bus": "Music",
            "base_db": track["base_db"],
            "loop": True,
            "duration_ms": DURATION_MS,
            "file_rel": f"generated_wave2/music/{path.name}",
            "status": "missing",
            "credits_used": credits.get(track["id"]),
            "elevenlabs_prompt": track["prompt"],
        }
        if path.is_file():
            data = path.read_bytes()
            entry["size_bytes"] = len(data)
            try:
                entry.update(inspect_mp3(data))
                if len(data) <= MIN_BYTES:
                    raise ValueError(f"only {len(data)} bytes")
                entry["status"] = "ok"
                good += 1
            except ValueError as err:
                entry["status"] = "invalid"
                errors[track["id"]] = str(err)
        if track["id"] in errors:
            entry["error"] = errors[track["id"]]
        entries.append(entry)
    manifest = {
        "version": 1,
        "pack": "wave2_music",
        "notes": "Wave 2 fragment. file_rel is relative to assets/audio/, as in audio_manifest.json. "
                 "Regenerate with tools/generate_wave2_music.py.",
        "endpoint": "/v1/music",
        "music_tracks": entries,
    }
    WAVE2_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"\n{'file':<34}{'KB':>8}{'sec':>8}{'kbps':>6}{'credits':>9}  status")
    for e in entries:
        used = e["credits_used"]
        print(f"{Path(e['file_rel']).name:<34}{e.get('size_bytes', 0) / 1024:>8.1f}"
              f"{e.get('duration_sec', 0):>8.2f}{e.get('bitrate_kbps', 0):>6}"
              f"{'?' if used is None else used:>9}  {e['status']}")
    return good


def main():
    parser = argparse.ArgumentParser(description="Generate the Wave 2 music pack via ElevenLabs.")
    parser.add_argument("--dry-run", action="store_true", help="show the plan without calling the API")
    parser.add_argument("--verify", action="store_true", help="check files and rewrite the manifest only")
    parser.add_argument("--only", nargs="+", choices=[t["id"] for t in TRACKS], metavar="ID")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    credits, errors = load_credits(), {}
    if args.verify:
        return 0 if write_manifest(credits, errors) == len(TRACKS) else 1

    jobs = [t for t in TRACKS
            if (not args.only or t["id"] in args.only)
            and (args.overwrite or not (MUSIC_DIR / f"{t['id']}.mp3").exists())]
    key = sfx_mod.load_key()
    if args.dry_run:
        print(f"{len(jobs)} of {len(TRACKS)} tracks to generate. Key: {'found' if key else 'missing'}")
        for track in jobs:
            print(f"  {track['id']}: {track['prompt']}")
        return 0
    if not key:
        print(sfx_mod.SETUP_HINT, file=sys.stderr)
        return 2

    before, limit = check_usage(key)
    print(f"Credits before: {before:,} / {limit:,}")
    for track in jobs:
        print(f"  {track['id']} ...", end=" ", flush=True)
        try:
            data, cost = compose(key, track["prompt"])
        except QuotaExceeded as err:
            errors[track["id"]] = str(err)
            print(f"QUOTA HIT, stopping: {err}")
            break
        except (RuntimeError, OSError) as err:
            errors[track["id"]] = str(err).replace(key, "<key>")
            print(f"FAILED: {errors[track['id']]}")
            continue
        sfx_mod.save(MUSIC_DIR / f"{track['id']}.mp3", data)
        credits[track["id"]] = cost
        print(f"{len(data) / 1024:.1f} KB, credits {'not reported' if cost is None else cost}", flush=True)

    good = write_manifest(credits, errors)
    after, limit = check_usage(key)
    print(f"\nCredits after: {after:,} / {limit:,} (account change during run: {after - before:,}, "
          "including any other job on the same account)")
    return 0 if good == len(TRACKS) else 1


if __name__ == "__main__":
    sys.exit(main())
