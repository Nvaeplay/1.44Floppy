# Floppy Quest - release build + size gate.
# The build FAILS if the shipping footprint exceeds one floppy.

$ErrorActionPreference = 'Stop'
$root  = Split-Path $PSScriptRoot -Parent
$out   = Join-Path $root 'build'
$limit = 1747560

New-Item -ItemType Directory -Force $out | Out-Null

zig cc `
    -target x86_64-windows-gnu `
    -Os -s '-Wl,--subsystem,windows' `
    -DUNICODE -D_UNICODE `
    -Werror=unterminated-string-initialization `
    -fno-stack-protector `
    -ffunction-sections -fdata-sections '-Wl,--gc-sections' `
    -o (Join-Path $out 'floppy.exe') `
    (Join-Path $root 'src\main.c') `
    -lkernel32 -luser32 -lgdi32 -lwinmm

if ($LASTEXITCODE -ne 0) { throw "compile failed" }

& (Join-Path $PSScriptRoot 'size.ps1')
