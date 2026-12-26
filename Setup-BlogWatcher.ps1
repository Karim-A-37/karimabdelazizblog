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

Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser -Force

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

schtasks /Delete /TN $TaskName /F 2>&1 | Out-Null
$tmpXml = Join-Path $env:TEMP "KarimBlogWatcher.xml"
[System.IO.File]::WriteAllText($tmpXml, $taskXml, [System.Text.Encoding]::Unicode)
schtasks /Create /TN $TaskName /XML $tmpXml /F
Remove-Item $tmpXml -Force -ErrorAction SilentlyContinue

if ($LASTEXITCODE -ne 0) {
    throw "Failed to register scheduled task '$TaskName'."
}

schtasks /Run /TN $TaskName
Write-Host "Task '$TaskName' registered and started! Logs: $HugoSitePath\watcher.log" -ForegroundColor Green
