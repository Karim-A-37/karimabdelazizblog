<#
.SYNOPSIS
  Registers BlogWatcher.ps1 in Windows Task Scheduler to auto-start at user logon.
#>
param(
    [string]$VaultPath = "D:\Obsidian",
    [switch]$Elevated
)

$ErrorActionPreference = "Stop"
$HugoSitePath  = $PSScriptRoot
$PortableGit   = Join-Path $HugoSitePath ".tools\git\cmd\git.exe"
$WatcherScript = Join-Path $HugoSitePath "BlogWatcher.ps1"
$TaskName      = "KarimBlogWatcher"

Write-Host "`n=== Karim's Blog Watcher Setup ===" -ForegroundColor Cyan

if (-not (Test-Path $PortableGit)) { throw "Portable git not found at $PortableGit" }
if (-not (Get-Command python -ErrorAction SilentlyContinue)) { throw "Python not found on PATH." }
if (-not (Test-Path $VaultPath)) { throw "Obsidian vault not found at $VaultPath" }
if (-not (Test-Path $WatcherScript)) { throw "BlogWatcher.ps1 not found at $WatcherScript" }

try { Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser -Force -ErrorAction SilentlyContinue } catch {}

Push-Location $HugoSitePath
try {
    & $PortableGit config http.schannelCheckRevoke false
} finally {
    Pop-Location
}

$currentUser = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$runLevel = if ($Elevated) { "HighestAvailable" } else { "LeastPrivilege" }

$taskXml = @"
<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>Karim Blog Auto-Deploy Watcher - syncs D:\Obsidian to GitHub on save</Description>
  </RegistrationInfo>
  <Triggers>
    <LogonTrigger>
      <Enabled>true</Enabled>
      <Delay>PT30S</Delay>
    </LogonTrigger>
  </Triggers>
  <Principals>
    <Principal id="Author">
      <UserId>$currentUser</UserId>
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>$runLevel</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>
    <Priority>7</Priority>
    <RestartOnFailure>
      <Interval>PT1M</Interval>
      <Count>10</Count>
    </RestartOnFailure>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>powershell.exe</Command>
      <Arguments>-WindowStyle Hidden -ExecutionPolicy Bypass -File "$WatcherScript"</Arguments>
      <WorkingDirectory>$HugoSitePath</WorkingDirectory>
    </Exec>
  </Actions>
</Task>
"@

$prevPref = $ErrorActionPreference
$ErrorActionPreference = "Continue"
schtasks /Delete /TN $TaskName /F 2>&1 | Out-Null
$tmpXml = Join-Path $env:TEMP "KarimBlogWatcher.xml"
[System.IO.File]::WriteAllText($tmpXml, $taskXml, [System.Text.Encoding]::Unicode)
schtasks /Create /TN $TaskName /XML $tmpXml /F 2>&1 | Out-Null
$taskExit = $LASTEXITCODE
Remove-Item $tmpXml -Force -ErrorAction SilentlyContinue
$ErrorActionPreference = $prevPref

if ($taskExit -eq 0) {
    schtasks /Run /TN $TaskName | Out-Null
    Write-Host "Task '$TaskName' registered in Task Scheduler and started! Logs: $HugoSitePath\watcher.log" -ForegroundColor Green
} else {
    Write-Host "Task Scheduler requires Administrator; installing user Startup-folder auto-launcher instead..." -ForegroundColor Yellow
    $startupDir = [Environment]::GetFolderPath("Startup")
    $vbsPath    = Join-Path $startupDir "KarimBlogWatcher.vbs"
    $vbsContent = "Set shell = CreateObject(""WScript.Shell"")`r`nshell.Run ""powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File """"$WatcherScript"""""", 0, False`r`n"
    [System.IO.File]::WriteAllText($vbsPath, $vbsContent, [System.Text.Encoding]::ASCII)
    Start-Process -FilePath "powershell.exe" -ArgumentList "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$WatcherScript`"" -WorkingDirectory $HugoSitePath -WindowStyle Hidden
    Write-Host "Startup launcher created at $vbsPath and watcher started in background! Logs: $HugoSitePath\watcher.log" -ForegroundColor Green
}
