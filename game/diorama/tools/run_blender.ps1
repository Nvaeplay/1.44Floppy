# Runs Blender 4.5 LTS headlessly via the Microsoft Store launcher alias,
# waits cleanly for the child blender.exe process to finish, and prints its log.
param(
    [Parameter(Mandatory = $true)]
    [string]$ScriptPath,
    [string]$LogPath = "",
    [int]$TimeoutSeconds = 180
)

$ErrorActionPreference = 'Stop'
$launcher = Join-Path $env:LOCALAPPDATA 'Microsoft\WindowsApps\blender-launcher.exe'
if (-not (Test-Path $launcher)) {
    throw "Blender launcher not found at $launcher"
}

$resolvedScript = (Resolve-Path $ScriptPath).Path
if (-not $LogPath) {
    $LogPath = "$resolvedScript.blender.log"
}
if (Test-Path $LogPath) { Remove-Item $LogPath -Force }

# Snapshot existing blender PIDs so we only wait on our spawned process.
$before = @(Get-Process -Name blender -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Id)

& $launcher --background --factory-startup --python $resolvedScript --python-exit-code 1 --log-file $LogPath | Out-Null

# Wait briefly for blender.exe child process to appear, then wait until it exits.
$deadline = (Get-Date).AddSeconds($TimeoutSeconds)
$spawned = @()
for ($i = 0; $i -lt 30; $i++) {
    $now = @(Get-Process -Name blender -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Id)
    $spawned = @($now | Where-Object { $before -notcontains $_ })
    if ($spawned.Count -gt 0) { break }
    Start-Sleep -Milliseconds 100
}

while ($spawned.Count -gt 0 -and (Get-Date) -lt $deadline) {
    $alive = @(Get-Process -Id $spawned -ErrorAction SilentlyContinue)
    if ($alive.Count -eq 0) { break }
    Start-Sleep -Milliseconds 250
}

if ((Get-Date) -ge $deadline) {
    Get-Process -Id $spawned -ErrorAction SilentlyContinue | Stop-Process -Force
    throw "Blender timed out after $TimeoutSeconds seconds"
}

if (Test-Path $LogPath) {
    Get-Content $LogPath
}
