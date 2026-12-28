# 1.44 Floppy — Secure ElevenLabs Audio Integration Guide

> **Security Rule (Non-Negotiable):** NEVER store `ELEVENLABS_API_KEY` inside `K:\Data\Code\Projects\1.44Floppy\`, inside any `.gd`/`.py`/`.json` file, or inside any Proton Drive–synced folder (`Pictures`, `Videos`, `K:\Gallery`, `Proton Drive\`). Always keep credentials in Windows User Environment Variables or `%LOCALAPPDATA%\1.44Floppy\.env` on `C:`.

## 1. How to Securely Connect Your ElevenLabs Account

### Option A — Windows User Environment Variable (Recommended)
Run this once in PowerShell (replacing `<your-key>` with your ElevenLabs API key from [elevenlabs.io/app/settings/api-keys](https://elevenlabs.io/app/settings/api-keys)):
```powershell
[Environment]::SetEnvironmentVariable("ELEVENLABS_API_KEY", "<your-key>", "User")
```
Then restart your terminal/editor so new processes inherit `$env:ELEVENLABS_API_KEY`.

### Option B — Local Runtime `.env` on `C:` (Outside Git & Outside Proton Drive)
Create `C:\Users\edbeltran\AppData\Local\1.44Floppy\.env` containing one line:
```env
ELEVENLABS_API_KEY=<your-key>
```

### API Key Permissions Needed
- Only the **Text-to-Sound-Effects (`sound_generation`)** permission is required (you do NOT need voice cloning or account-admin scopes).
- Ensure your account is on a **Paid ElevenLabs plan** (Starter / Creator / Pro+) before shipping generated SFX in a commercial/public game release (per ElevenLabs ElevenCreative Exhibit 4: Sound Effects).

## 2. How the Sound Design Pipeline Uses It
1. **Manifest:** `game/cozy_lab/assets/audio/audio_manifest.json` defines every sound category (environmental beds, surface footsteps, breathing, magic & combat, 6-stage crystal harvesting, loot/inventory, extraction), its ElevenLabs text prompt, duration, loopability, bus routing, and spatial parameters.
2. **Batch Generator:** `game/cozy_lab/tools/generate_elevenlabs_sfx.py` reads `ELEVENLABS_API_KEY` from the environment or `%LOCALAPPDATA%\1.44Floppy\.env`, generates missing `.mp3`/`.wav` assets cleanly into `game/cozy_lab/assets/audio/generated/` (with `--dry-run`, `--category`, and `--limit` flags to control credit spend!), and never logs or prints your API key.
3. **Runtime Engine (`game/cozy_lab/scripts/cozy_audio.gd`):** On startup, `CozyAudio` inspects `audio_manifest.json`:
   - If a generated ElevenLabs audio file exists on disk for a cue, it loads and streams it automatically with spatial 3D attenuation, variation pitch/gain jitter, and bus routing.
   - If a file hasn't been generated yet, `CozyAudio` falls back seamlessly to its built-in layered procedural `AudioStreamWAV` synthesizer so every single gameplay hook stays audible and error-free today!

## 3. Running Generation Once Your Key Is Set
```powershell
# Preview prompts & estimated character/credit cost without calling the API:
python K:\Data\Code\Projects\1.44Floppy\game\cozy_lab\tools\generate_elevenlabs_sfx.py --dry-run

# Generate a single category first (e.g. crystal harvesting sequence):
python K:\Data\Code\Projects\1.44Floppy\game\cozy_lab\tools\generate_elevenlabs_sfx.py --category crystal

# Generate all missing manifest sounds:
python K:\Data\Code\Projects\1.44Floppy\game\cozy_lab\tools\generate_elevenlabs_sfx.py
```
