$repoRoot = $PSScriptRoot
$vbsPath  = Join-Path $repoRoot "Blog Dashboard.vbs"
$icoPath  = Join-Path $repoRoot "dashboard\ui\icon.ico"
$desktop  = [Environment]::GetFolderPath("Desktop")
$lnkPath  = Join-Path $desktop "Blog Control Center.lnk"

$wsh = New-Object -ComObject WScript.Shell
$sc  = $wsh.CreateShortcut($lnkPath)
$sc.TargetPath       = "wscript.exe"
$sc.Arguments        = "`"$vbsPath`""
$sc.WorkingDirectory = $repoRoot
$sc.Description      = "Karim's Blog Control Center Native Desktop App"
if (Test-Path $icoPath) {
    $sc.IconLocation = "$icoPath,0"
} else {
    $sc.IconLocation = "%SystemRoot%\System32\shell32.dll,13"
}
$sc.Save()

Write-Host "Desktop shortcut created: $lnkPath" -ForegroundColor Green
