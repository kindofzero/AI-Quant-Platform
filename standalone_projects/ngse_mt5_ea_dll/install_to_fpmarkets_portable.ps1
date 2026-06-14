$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$Mt5Root = "D:\MT5_robot\FPMarketsPortable"
$ExpertsDir = Join-Path $Mt5Root "MQL5\Experts"
$LibrariesDir = Join-Path $Mt5Root "MQL5\Libraries"

$DllPath = Join-Path $ProjectRoot "bin\ngse_bridge.dll"
$EaPath = Join-Path $ProjectRoot "mql5\NGSE_DLL_EA.mq5"

if (-not (Test-Path $DllPath)) {
    throw "DLL not found: $DllPath. Run .\dll\build_dll.ps1 first."
}
if (-not (Test-Path $EaPath)) {
    throw "EA not found: $EaPath"
}
if (-not (Test-Path $ExpertsDir)) {
    throw "MT5 Experts dir not found: $ExpertsDir"
}
if (-not (Test-Path $LibrariesDir)) {
    throw "MT5 Libraries dir not found: $LibrariesDir"
}

Copy-Item -LiteralPath $DllPath -Destination (Join-Path $LibrariesDir "ngse_bridge.dll") -Force
Copy-Item -LiteralPath $EaPath -Destination (Join-Path $ExpertsDir "NGSE_DLL_EA.mq5") -Force

Write-Host "Installed EA:  $(Join-Path $ExpertsDir 'NGSE_DLL_EA.mq5')"
Write-Host "Installed DLL: $(Join-Path $LibrariesDir 'ngse_bridge.dll')"
Write-Host "Next: open MetaEditor, compile NGSE_DLL_EA.mq5, and enable Allow DLL imports in MT5."

