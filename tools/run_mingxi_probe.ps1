<#
.SYNOPSIS
    ROCKY AI V3.2 - MingXi read-only data channel probe (one click).

.DESCRIPTION
    Runs the read-only probe and writes a JSON report.
    It does NOT read process memory, inject, hook, or modify MingXi files.
    It does NOT use screenshots or OCR.

.PARAMETER WatchSeconds
    How long to watch the MingXi folders for file changes (seconds).

.PARAMETER OutFile
    Where to write the JSON report.
#>
param(
  [int]$WatchSeconds = 15,
  [string]$OutFile = ""
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root

if ($OutFile -eq "") {
  $OutFile = Join-Path $root "data\probe\mingxi_probe_report.json"
}

# find a usable python: env var > python > py -3
$pythonExe = $null
if ($env:ROCKY_PYTHON -and (Test-Path -LiteralPath $env:ROCKY_PYTHON)) {
  $pythonExe = $env:ROCKY_PYTHON
} else {
  $cmd = Get-Command python -ErrorAction SilentlyContinue
  if ($cmd) { $pythonExe = $cmd.Source }
}
if (-not $pythonExe) {
  $cmd = Get-Command py -ErrorAction SilentlyContinue
  if ($cmd) { $pythonExe = $cmd.Source }
}
if (-not $pythonExe) {
  Write-Host "Python not found. Set ROCKY_PYTHON to the python.exe path." -ForegroundColor Red
  exit 1
}

Write-Host "ROCKY AI V3.2 MingXi read-only probe"
Write-Host ("Python : " + $pythonExe)
Write-Host ("Report : " + $OutFile)
Write-Host ""

& $pythonExe -m tools.mingxi_probe --watch $WatchSeconds --out $OutFile
$code = $LASTEXITCODE

Write-Host ""
if ($code -eq 0) {
  Write-Host "Probe finished. JSON report:" -ForegroundColor Green
  Write-Host ("  " + $OutFile)
} else {
  Write-Host ("Probe failed with exit code " + $code) -ForegroundColor Red
}
exit $code
