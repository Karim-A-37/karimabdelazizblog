<#
.SYNOPSIS
  Syncs D:\Obsidian -> Hugo, verifies links/images, builds (if local Hugo is allowed), and pushes to GitHub.
#>
param(
    [string]$VaultPath = "D:\Obsidian",
    [string]$Branch    = "main",
    [string]$Message   = "",
    [switch]$NoPush,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$HugoSitePath = $PSScriptRoot
$PortableGit  = Join-Path $HugoSitePath ".tools\git\cmd"
$PortableHugo = Join-Path $HugoSitePath ".tools\hugo"
$env:PATH     = "$PortableGit;$PortableHugo;$env:PATH"
$SyncScript   = Join-Path $HugoSitePath "scripts\sync_obsidian.py"

function Test-LocalHugo {
    $hugoExe = Join-Path $PortableHugo "hugo.exe"
    if (-not (Test-Path $hugoExe)) { return $false }
    try {
        $null = & $hugoExe version 2>&1
        return ($LASTEXITCODE -eq 0)
    } catch {
        return $false
    }
}

Write-Host "[1/3] Syncing Obsidian vault ($VaultPath) -> Hugo..." -ForegroundColor Cyan
$syncArgs = @($SyncScript, "--vault", $VaultPath, "--site", $HugoSitePath)
if ($DryRun) { $syncArgs += "--dry-run" } else { $syncArgs += "--verify" }
& python @syncArgs
if ($LASTEXITCODE -ne 0) { throw "Obsidian sync/verify failed." }

if ($DryRun) {
    Write-Host "Dry run complete. No files modified." -ForegroundColor Yellow
    exit 0
}

Push-Location $HugoSitePath
try {
    Write-Host "[2/3] Checking Hugo build..." -ForegroundColor Cyan
    if (Test-LocalHugo) {
        & hugo --gc
        if ($LASTEXITCODE -ne 0) { throw "Hugo build failed." }
        Write-Host "    Local Hugo build succeeded." -ForegroundColor Green
    } else {
        Write-Host "    Local hugo.exe is blocked by Windows Application Control; GitHub Actions will build public/ on push." -ForegroundColor Yellow
    }

    if ($NoPush) {
        Write-Host "[3/3] -NoPush specified; skipping git commit & push." -ForegroundColor Yellow
        exit 0
    }

    Write-Host "[3/3] Committing and pushing to origin/$Branch..." -ForegroundColor Cyan
    & git add -A
    $dirty = & git status --porcelain
    if (-not $dirty) {
        Write-Host "    Nothing new to commit." -ForegroundColor Green
        exit 0
    }

    $commitMsg = if ($Message) { $Message } else { "Publish blog update: $(Get-Date -Format 'yyyy-MM-dd HH:mm')" }
    & git commit -m $commitMsg
    & git -c http.schannelCheckRevoke=false pull --rebase --autostash origin $Branch
    if ($LASTEXITCODE -ne 0) { throw "git pull --rebase failed." }
    & git -c http.schannelCheckRevoke=false push origin $Branch
    if ($LASTEXITCODE -ne 0) { throw "git push failed." }
    Write-Host "    Pushed! GitHub Actions & Cloudflare Pages will update karimabdelazizblog.tech shortly." -ForegroundColor Green
} finally {
    Pop-Location
}
