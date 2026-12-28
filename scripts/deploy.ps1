<#
.SYNOPSIS
    Mirrors the Godot game runtime from K: (source/archive HDD) to C: (NVMe) at
    %LOCALAPPDATA%\Programs\1.44Floppy\game so testing and daily play run off NVMe.

.DESCRIPTION
    Follows the standing "Build on K:, run from C:" rule:
      - Source & Git stay on K:\Data\Code\Projects\1.44Floppy
      - Runnable Godot project mirrors to %LOCALAPPDATA%\Programs\1.44Floppy\game
      - Writable runtime saves & .env stay separate under %LOCALAPPDATA%\1.44Floppy
#>
param(
    [switch]$Launch,
    [string]$Scene = ""
)

$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$SourceGame  = Join-Path $ProjectRoot "game"
$InstallRoot = Join-Path $env:LOCALAPPDATA "Programs\1.44Floppy"
$TargetGame  = Join-Path $InstallRoot "game"

# Safety guard before robocopy /MIR: target MUST be this project's own install subfolder.
if (-not (Test-Path $SourceGame)) {
    throw "Source game directory not found: $SourceGame"
}
if ($TargetGame -notlike "*\Programs\1.44Floppy\game") {
    throw "Refusing to mirror into unexpected target path: $TargetGame"
}

New-Item -ItemType Directory -Force -Path $TargetGame | Out-Null

# Mirror runtime files cleanly, skipping heavy dev-only caches, blender spikes & raw GPU captures.
$robocopyArgs = @(
    $SourceGame,
    $TargetGame,
    "/MIR",
    "/NFL", "/NDL", "/NJH", "/NJS", "/NP",
    "/XD", ".godot", "blender_spike", "captures", "__pycache__",
    "/XF", "*.blend1", "*.blend2", "*.blender.log", "*.tmp", ".env"
)

& robocopy @robocopyArgs | Out-Null
$rc = $LASTEXITCODE
# Robocopy exit codes 0-7 indicate success (copied/synced/extra removed).
if ($rc -ge 8) {
    throw "robocopy failed with exit code $rc"
}

Write-Host "Deployed game runtime to NVMe: $TargetGame (robocopy exit $rc)"

if ($Launch) {
    $godotArgs = @("--path", $TargetGame)
    if ($Scene -ne "") {
        $godotArgs += $Scene
    }
    Write-Host "Launching Godot from NVMe C: ..."
    & godot @godotArgs
}
