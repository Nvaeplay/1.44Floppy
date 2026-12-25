#!/usr/bin/env python3
"""Generates the cues in audio_manifest.json with the ElevenLabs sound effects API.

    python game/cozy_lab/tools/generate_elevenlabs_sfx.py --dry-run
    python game/cozy_lab/tools/generate_elevenlabs_sfx.py --category crystal --limit 3

The API key comes only from the ELEVENLABS_API_KEY environment variable or from
%LOCALAPPDATA%\\1.44Floppy\\.env. It is never printed and never written anywhere.
Setup: docs/ELEVENLABS_AUDIO_SETUP.md. Needs nothing beyond the standard library.
"""

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

AUDIO_DIR = Path(__file__).resolve().parent.parent / "assets" / "audio"
MANIFEST = AUDIO_DIR / "audio_manifest.json"
API_URL = "https://api.elevenlabs.io/v1/sound-generation"
KEY_NAME = "ELEVENLABS_API_KEY"
MIN_SECONDS, MAX_SECONDS = 0.5, 30.0  # what the API accepts
CREDITS_PER_SECOND = 40  # published rate when a duration is given; check your own plan
TIMEOUT = 120
RETRIES = 3
SETUP_HINT = f"""No {KEY_NAME} found.
Set it as a Windows user environment variable or in %LOCALAPPDATA%\\1.44Floppy\\.env,
never inside the project folder. Steps: docs/ELEVENLABS_AUDIO_SETUP.md"""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect would carry the key to another address, so it counts as an error."""

    def redirect_request(self, *_args):
        return None


def env_file():
    base = os.environ.get("LOCALAPPDATA")
    return Path(base) / "1.44Floppy" / ".env" if base else None


def load_windows_user_env(name):
    if sys.platform != "win32":
        return ""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as reg:
            value, _kind = winreg.QueryValueEx(reg, name)
            return str(value).strip()
    except OSError:
        return ""


def load_key():
    key = os.environ.get(KEY_NAME, "").strip()
    if key:
        return key
    path = env_file()
    if path is not None:
        try:
            if path.is_file():
                for line in path.read_text(encoding="utf-8-sig").splitlines():
                    name, found, value = line.strip().removeprefix("export ").partition("=")
                    if found and name.strip() == KEY_NAME:
                        val = value.strip().strip("\"'")
                        if val:
                            return val
        except OSError:
            pass
    return load_windows_user_env(KEY_NAME)


def load_manifest():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    ids = [cue["id"] for cue in manifest["cues"]]
    if len(ids) != len(set(ids)):
        raise ValueError("two cues share an id")
    return manifest


def seconds_of(cue):
    return min(MAX_SECONDS, max(MIN_SECONDS, float(cue["duration_sec"])))


def takes_of(cue):
    """The file of each variation: step_stone.mp3, step_stone_2.mp3, step_stone_3.mp3."""
    first = (AUDIO_DIR / cue["file_rel"]).resolve()
    if AUDIO_DIR.resolve() not in first.parents:
        raise ValueError(f"{cue['id']}: file_rel leaves the audio folder")
    return [first if k == 1 else first.with_name(f"{first.stem}_{k}{first.suffix}")
            for k in range(1, int(cue["variations"]) + 1)]


def request_sound(key, cue, influence):
    body = {
        "text": cue["elevenlabs_prompt"],
        "duration_seconds": seconds_of(cue),
        "prompt_influence": influence,
        "loop": bool(cue["loop"]),
    }
    request = urllib.request.Request(API_URL, json.dumps(body).encode("utf-8"), {
        "xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg"})
    opener = urllib.request.build_opener(NoRedirect)
    for attempt in range(1, RETRIES + 1):
        try:
            with opener.open(request, timeout=TIMEOUT) as answer:
                sound = answer.read()
                kind = answer.headers.get("Content-Type", "")
            if not sound or "json" in kind or "text" in kind:
                raise RuntimeError(f"expected audio, got {len(sound)} bytes of {kind or 'nothing known'}")
            return sound
        except urllib.error.HTTPError as error:
            # Only refusals are tried again: they cost nothing.
            if error.code == 429 and attempt < RETRIES:
                time.sleep(4 * attempt)
                continue
            detail = error.read(600).decode("utf-8", "replace").replace(key, "<key>")
            raise RuntimeError(f"HTTP {error.code}: {detail}") from None


def save(path, sound):
    """Through a side file, so a broken run leaves no half-written sound."""
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    part.write_bytes(sound)
    part.replace(path)


def print_plan(cues, jobs):
    due = {path for _, path in jobs}
    category = None
    for cue in cues:
        if cue["category"] != category:
            category = cue["category"]
            print(f"\n[{category}]")
        takes = takes_of(cue)
        marks = "loop" if cue["loop"] else "once"
        print(f"  {cue['id']:<24}{cue['bus']:<9}{'3D' if cue['spatial'] else '2D'} {marks}  "
              f"{seconds_of(cue):>4.1f} s x{len(takes)}  to generate: {sum(p in due for p in takes)}")
        print(f"      {cue['elevenlabs_prompt']}")


def parse_args(categories, ids):
    parser = argparse.ArgumentParser(description="Generate the game's sound effects with ElevenLabs.")
    parser.add_argument("--dry-run", action="store_true", help="show the plan without calling the API")
    parser.add_argument("--category", choices=categories, help="only this category")
    parser.add_argument("--id", choices=ids, metavar="ID", help="only this cue")
    parser.add_argument("--limit", type=int, metavar="N", help="generate at most N files")
    parser.add_argument("--overwrite", action="store_true", help="replace files that already exist")
    args = parser.parse_args()
    if args.limit is not None and args.limit < 0:
        parser.error("--limit must be 0 or more")
    return args


def main():
    try:
        manifest = load_manifest()
    except (OSError, ValueError, KeyError) as error:
        print(f"Cannot use {MANIFEST}: {error}", file=sys.stderr)
        return 1
    every = manifest["cues"]
    args = parse_args(list(dict.fromkeys(c["category"] for c in every)), [c["id"] for c in every])

    cues = [c for c in every if args.category in (None, c["category"]) and args.id in (None, c["id"])]
    jobs = [(c, path) for c in cues for path in takes_of(c) if args.overwrite or not path.exists()]
    total = sum(len(takes_of(c)) for c in cues)
    kept = total - len(jobs)
    jobs = jobs[:args.limit]
    seconds = sum(seconds_of(c) for c, _ in jobs)
    summary = (f"{len(cues)} cues, {total} files: {kept} already there, {len(jobs)} to generate, "
               f"{seconds:.1f} s of sound, about {seconds * CREDITS_PER_SECOND:.0f} credits")

    key = load_key()
    if args.dry_run:
        print_plan(cues, jobs)
        print(f"\n{summary}\nDry run: nothing was sent. API key: {'found' if key else 'not set'}")
        if not key:
            print(f"\n{SETUP_HINT}")
        return 0

    print(summary)
    if not jobs:
        return 0
    if not key:
        print(f"\n{SETUP_HINT}", file=sys.stderr)
        return 2
    if not (key.isascii() and key.isprintable()) or " " in key:
        print(f"{KEY_NAME} holds characters no key has. Copy it again.", file=sys.stderr)
        return 2

    influence = float(manifest.get("prompt_influence", 0.3))
    for done, (cue, path) in enumerate(jobs):
        print(f"[{done + 1}/{len(jobs)}] {path.name} ...", end=" ", flush=True)
        try:
            sound = request_sound(key, cue, influence)
            save(path, sound)
        except (OSError, RuntimeError) as error:
            # What fails once, such as a bad key or no credits, would fail for the rest too.
            print(f"failed\n{error}\nStopped with {done} of {len(jobs)} generated. Run again to go on.", file=sys.stderr)
            return 1
        print(f"{len(sound) / 1024:.0f} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
