$repoRoot = $PSScriptRoot
$vbsPath  = Join-Path $repoRoot "Blog Dashboard.vbs"
$desktop  = [Environment]::GetFolderPath("Desktop")
$lnkPath  = Join-Path $desktop "Blog Control Center.lnk"

$wsh = New-Object -ComObject WScript.Shell
$sc  = $wsh.CreateShortcut($lnkPath)
$sc.TargetPath       = "wscript.exe"
$sc.Arguments        = "`"$vbsPath`""
$sc.WorkingDirectory = $repoRoot
$sc.Description      = "Karim's Blog Control Center Desktop Dashboard"
$sc.IconLocation     = "%SystemRoot%\System32\shell32.dll,13"
$sc.Save()

Write-Host "Shortcut created: $lnkPath" -ForegroundColor Green
