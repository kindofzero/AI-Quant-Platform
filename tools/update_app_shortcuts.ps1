param(
    [string]$ProjectRoot = "D:\MT5_robot\017_CatBoost"
)

$ErrorActionPreference = "Stop"

$root = (Resolve-Path $ProjectRoot).Path
$target = Join-Path $root "run_app.bat"
$icon = Join-Path $root "assets\ai_quant_platform.ico"

if (-not (Test-Path $target)) {
    throw "Launcher not found: $target"
}
if (-not (Test-Path $icon)) {
    throw "Icon not found: $icon"
}

$desktopCandidates = New-Object System.Collections.Generic.List[string]
$shellDesktop = [Environment]::GetFolderPath("Desktop")
if ($shellDesktop) {
    $desktopCandidates.Add($shellDesktop)
}
if ($env:OneDrive) {
    $desktopCandidates.Add((Join-Path $env:OneDrive "Desktop"))
}
$desktopCandidates.Add((Join-Path $env:USERPROFILE "Desktop"))

$shortcutDirs = $desktopCandidates |
    Where-Object { $_ -and (Test-Path $_) } |
    Select-Object -Unique

$wsh = New-Object -ComObject WScript.Shell

function Set-AppShortcut {
    param([string]$ShortcutPath)

    $shortcut = $wsh.CreateShortcut($ShortcutPath)
    $shortcut.TargetPath = $target
    $shortcut.WorkingDirectory = $root
    $shortcut.IconLocation = "$icon,0"
    $shortcut.Description = "AI Quant Platform"
    $shortcut.Save()
}

foreach ($dir in $shortcutDirs) {
    $defaultShortcut = Join-Path $dir "AI Quant Platform.lnk"
    if (Test-Path $defaultShortcut) {
        Set-AppShortcut -ShortcutPath $defaultShortcut
    }
}

$primaryDesktop = $shortcutDirs | Select-Object -First 1
if ($primaryDesktop) {
    $primaryShortcut = Join-Path $primaryDesktop "AI Quant Platform.lnk"
    if (-not (Test-Path $primaryShortcut)) {
        Set-AppShortcut -ShortcutPath $primaryShortcut
    }
}
