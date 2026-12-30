# ============================================================
#  BlogWatcher.ps1  —  Karim's Blog Auto-Deploy Watcher
#  Zero-CPU event-driven sleep mode:
#    - Sleeps via OS kernel Wait-Event (0% CPU, no polling)
#    - Wakes only when a .md or image file changes in posts/ or projects/
#    - Waits QuietSeconds after the last edit, then syncs, rebases, & pushes
# ============================================================

# ── Editable Configuration ──────────────────────────────────
$ObsidianVaultPath = "D:\Obsidian"
$GitBranch         = "main"
$QuietSeconds      = 15
$CooldownSeconds   = 20
# ────────────────────────────────────────────────────────────

$HugoSitePath = $PSScriptRoot
$PortableGit  = Join-Path $HugoSitePath ".tools\git\cmd"
$PortableHugo = Join-Path $HugoSitePath ".tools\hugo"
$env:PATH     = "$PortableGit;$PortableHugo;$env:PATH"

$SyncScript   = Join-Path $HugoSitePath "scripts\sync_obsidian.py"
$LogFile      = Join-Path $HugoSitePath "watcher.log"

$global:LastDeploy  = [DateTime]::MinValue
$global:IsDeploying = $false

$PythonCmd = $null
foreach ($cmd in @("python", "py", "python3")) {
    if (Get-Command $cmd -ErrorAction SilentlyContinue) {
        $PythonCmd = $cmd
        break
    }
}

function Write-Log {
    param(
        [string]$Msg,
        [ValidateSet("INFO","WARN","ERROR","STEP","OK")][string]$Level = "INFO"
    )
    if ((Test-Path $LogFile) -and ((Get-Item $LogFile).Length -gt 1MB)) {
        Get-Content $LogFile -Tail 200 | Set-Content $LogFile -Encoding UTF8
    }
    $ts   = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $line = "[$ts][$Level] $Msg"
    Add-Content -Path $LogFile -Value $line -Encoding UTF8
    Write-Host $line
}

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

function Test-WatchedFile {
    param($EventArgs)
    if ($null -eq $EventArgs) { return $false }
    $name = $EventArgs.Name
    if ([string]::IsNullOrWhiteSpace($name)) { return $false }
    if ($name -match '(^|[\\/])\.(obsidian|trash)([\\/]|$)') { return $false }
    if ($name -match '\.(tmp|swp|bak)$' -or $name -match '~$') { return $false }
    return ($name -match '\.(md|png|jpg|jpeg|gif|webp|svg|bmp|tiff|tif)$')
}

function Invoke-BlogDeploy {
    if ($global:IsDeploying) {
        Write-Log "Deploy already running - skipped." "WARN"
        return
    }
    $elapsed = ([DateTime]::Now - $global:LastDeploy).TotalSeconds
    if ($elapsed -lt $CooldownSeconds) {
        Write-Log "Cooldown ($([int]$elapsed)s < ${CooldownSeconds}s) - skipped." "WARN"
        return
    }

    $lockFile = Join-Path $HugoSitePath ".deploy.lock"
    if ((Test-Path $lockFile) -and (((Get-Date) - (Get-Item $lockFile).LastWriteTime).TotalMinutes -lt 10)) {
        Write-Log "Dashboard deploy in progress (.deploy.lock) - skipped." "WARN"
        return
    }
    $global:IsDeploying = $true
    $global:LastDeploy  = [DateTime]::Now
    Set-Content -Path $lockFile -Value ("{`"pid`":$PID,`"by`":`"watcher`"}") -Encoding UTF8

    try {
        Write-Log "====== DEPLOY START ======" "INFO"
        if (-not $PythonCmd) { throw "Python not found on PATH." }

        Write-Log "Syncing Obsidian vault -> Hugo..." "STEP"
        & $PythonCmd $SyncScript --vault $ObsidianVaultPath --site $HugoSitePath --verify 2>&1 | ForEach-Object {
            Write-Log "  sync: $_"
        }
        if ($LASTEXITCODE -ne 0) { throw "sync_obsidian.py failed." }
        Write-Log "Sync & verification complete." "OK"

        Push-Location $HugoSitePath
        if (Test-LocalHugo) {
            Write-Log "Building Hugo site locally..." "STEP"
            & hugo --gc 2>&1 | ForEach-Object { Write-Log "  hugo: $_" }
            if ($LASTEXITCODE -ne 0) { throw "Hugo build failed." }
            Write-Log "Local Hugo build complete." "OK"
        } else {
            Write-Log "Local hugo.exe blocked by Windows Application Control; GitHub Actions will build public/ on push." "INFO"
        }

        Write-Log "Committing, rebasing, and pushing to GitHub..." "STEP"
        & git add -A 2>&1 | Out-Null
        $dirty = & git status --porcelain 2>&1
        if ($dirty) {
            $commitMsg = "Auto-deploy: $(Get-Date -Format 'yyyy-MM-dd HH:mm')"
            & git commit -m $commitMsg 2>&1 | Out-Null
            & git -c http.schannelCheckRevoke=false pull --rebase --autostash origin $GitBranch 2>&1 | ForEach-Object { Write-Log "  git-pull: $_" }
            if ($LASTEXITCODE -ne 0) { throw "git pull --rebase failed." }
            & git -c http.schannelCheckRevoke=false push origin $GitBranch 2>&1 | ForEach-Object { Write-Log "  git-push: $_" }
            if ($LASTEXITCODE -ne 0) { throw "git push failed." }
            Write-Log "Pushed to GitHub ($GitBranch)." "OK"
        } else {
            Write-Log "No changes to commit." "OK"
        }

        Write-Log "====== DEPLOY DONE (returning to 0% CPU sleep) ======" "INFO"
    } catch {
        Write-Log "DEPLOY FAILED: $_" "ERROR"
    } finally {
        $global:IsDeploying = $false
        Remove-Item (Join-Path $HugoSitePath ".deploy.lock") -Force -ErrorAction SilentlyContinue
        Pop-Location -ErrorAction SilentlyContinue
    }
}

$watchFolders = @(
    (Join-Path $ObsidianVaultPath "posts"),
    (Join-Path $ObsidianVaultPath "projects")
) | Where-Object { Test-Path $_ }

if (-not $watchFolders) {
    Write-Log "No posts/ or projects/ folder found in $ObsidianVaultPath" "ERROR"
    exit 1
}

$watchers = @()
try {
    foreach ($folder in $watchFolders) {
        $w = New-Object System.IO.FileSystemWatcher
        $w.Path = $folder
        $w.Filter = "*.*"
        $w.InternalBufferSize = 65536
        $w.NotifyFilter = (
            [IO.NotifyFilters]::LastWrite -bor
            [IO.NotifyFilters]::FileName -bor
            [IO.NotifyFilters]::DirectoryName -bor
            [IO.NotifyFilters]::Size
        )
        $w.IncludeSubdirectories = $true
        $w.EnableRaisingEvents = $true
        $watchers += $w

        foreach ($evtName in @("Changed", "Created", "Deleted", "Renamed")) {
            $null = Register-ObjectEvent -InputObject $w -EventName $evtName
        }
        Write-Log "Watching: $folder" "OK"
    }

    Write-Log "Watcher armed in zero-CPU sleep mode (Wait-Event). Waiting for Obsidian changes..." "OK"

    while ($true) {
        # Block indefinitely at OS kernel level (0% CPU, zero polling)
        $ev = Wait-Event
        Remove-Event -EventIdentifier $ev.EventIdentifier -ErrorAction SilentlyContinue

        if (-not (Test-WatchedFile $ev.SourceEventArgs)) {
            continue
        }

        Write-Log "Change detected: $($ev.SourceEventArgs.Name) ($($ev.SourceEventArgs.ChangeType))"
        Write-Log "Waiting ${QuietSeconds}s quiet window after last edit..."

        # Sliding quiet window: reset timer if another watched file changes
        while ($true) {
            $more = Wait-Event -Timeout $QuietSeconds
            if ($null -eq $more) {
                break
            }
            Remove-Event -EventIdentifier $more.EventIdentifier -ErrorAction SilentlyContinue
            if (Test-WatchedFile $more.SourceEventArgs) {
                Write-Log "Edit activity: $($more.SourceEventArgs.Name) - resetting ${QuietSeconds}s timer..."
            }
        }

        Get-Event | Remove-Event -ErrorAction SilentlyContinue
        Invoke-BlogDeploy
    }
} finally {
    Get-EventSubscriber | Unregister-Event -ErrorAction SilentlyContinue
    Get-Event | Remove-Event -ErrorAction SilentlyContinue
    foreach ($w in $watchers) {
        $w.Dispose()
    }
}
