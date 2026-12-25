# Measure the shipping footprint against the floppy. Exits 1 if over.

$root  = Split-Path $PSScriptRoot -Parent
$out   = Join-Path $root 'build'
$limit = 1747560

$sum = (Get-ChildItem -Recurse -File $out | Measure-Object Length -Sum).Sum
if (-not $sum) { $sum = 0 }
$pct = [math]::Round(100 * $sum / $limit, 2)

Get-ChildItem -Recurse -File $out | ForEach-Object {
    "{0,12:N0}  {1}" -f $_.Length, $_.Name
}
"{0,12:N0}  TOTAL" -f $sum
"{0,12:N0}  LIMIT  ({1}% used, {2:N0} free)" -f $limit, $pct, ($limit - $sum)

if ($sum -gt $limit) { Write-Error "OVER FLOPPY BUDGET by $($sum - $limit) bytes"; exit 1 }
