<#
.SYNOPSIS
  Syncs D:\Obsidian -> Hugo and starts a local Hugo preview server (if local hugo.exe is allowed by Windows).
#>
param(
    [string]$VaultPath = "D:\Obsidian",
    [int]$Port = 1313
)

$ErrorActionPreference = "Stop"
$HugoSitePath = $PSScriptRoot
$PortableHugo = Join-Path $HugoSitePath ".tools\hugo"
$env:PATH     = "$PortableHugo;$env:PATH"
$SyncScript   = Join-Path $HugoSitePath "scripts\sync_obsidian.py"

Write-Host "Syncing Obsidian vault ($VaultPath)..." -ForegroundColor Cyan
& python $SyncScript --vault $VaultPath --site $HugoSitePath --verify
if ($LASTEXITCODE -ne 0) { throw "Sync failed." }

$hugoExe = Join-Path $PortableHugo "hugo.exe"
$canRunHugo = $false
if (Test-Path $hugoExe) {
    try {
        $null = & $hugoExe version 2>&1
        $canRunHugo = ($LASTEXITCODE -eq 0)
    } catch {
        $canRunHugo = $false
    }
}

if (-not $canRunHugo) {
    Write-Host ""
    Write-Host "Local hugo.exe is currently blocked by Windows Application Control (Smart App Control)." -ForegroundColor Yellow
    Write-Host "Your Obsidian sync + verification succeeded cleanly! To preview/deploy:" -ForegroundColor White
    Write-Host "  1. Push with .\Publish-Blog.ps1 (GitHub Actions builds public/ automatically), OR" -ForegroundColor White
    Write-Host "  2. Allow unsigned binaries / disable Smart App Control in Windows Security if you want local hugo server." -ForegroundColor White
    exit 0
}

Push-Location $HugoSitePath
try {
    Write-Host "Starting Hugo preview server at http://127.0.0.1:$Port ..." -ForegroundColor Green
    & $hugoExe server -D --bind 127.0.0.1 --port $Port
} finally {
    Pop-Location
}
