$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$Source = Join-Path $ProjectRoot "dll\ngse_bridge.cpp"
$OutDir = Join-Path $ProjectRoot "bin"
$OutDll = Join-Path $OutDir "ngse_bridge.dll"

New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

$clang = Get-Command clang++.exe -ErrorAction SilentlyContinue
if (-not $clang) {
    throw "clang++.exe was not found. Install LLVM or build this DLL with Visual Studio x64 Developer Tools."
}

& $clang.Source -std=c++17 -O2 -shared -o $OutDll $Source
if ($LASTEXITCODE -ne 0) {
    throw "DLL build failed with exit code $LASTEXITCODE"
}

Write-Host "Built: $OutDll"

