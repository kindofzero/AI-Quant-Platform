param(
    [string]$OutputRoot = "exports",
    [switch]$IncludeLogs,
    [switch]$IncludeCache,
    [switch]$IncludeMT5,
    [switch]$IncludeWslEnv
)

$ErrorActionPreference = "Stop"

$ProjectRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$Timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$BundleName = "AI_Quant_Platform_017_CatBoost_$Timestamp"
$BundleRoot = Join-Path $ProjectRoot (Join-Path $OutputRoot $BundleName)
$ZipPath = "$BundleRoot.zip"

$ExcludedDirectories = @(
    ".git",
    ".venv",
    "__pycache__",
    "catboost_info",
    "docx_render_top10"
)

if (-not $IncludeLogs) {
    $ExcludedDirectories += "logs"
}
if (-not $IncludeCache) {
    $ExcludedDirectories += "cache"
}
if (-not $IncludeWslEnv) {
    $ExcludedDirectories += ".wsl_mamba2_env"
}

$ExcludedFilePatterns = @(
    "*.pyc",
    "*.pyo",
    "*.tmp",
    "*.bak",
    "*.zip",
    "*.7z",
    "*.rar"
)

New-Item -ItemType Directory -Force -Path (Join-Path $ProjectRoot $OutputRoot) | Out-Null
if (Test-Path $BundleRoot) {
    Remove-Item -LiteralPath $BundleRoot -Recurse -Force
}
New-Item -ItemType Directory -Force -Path $BundleRoot | Out-Null

Write-Host "Creating deploy bundle:"
Write-Host "  Source: $ProjectRoot"
Write-Host "  Target: $BundleRoot"

function Test-IsExcludedDirectory {
    param([string]$RelativePath)
    $parts = $RelativePath -split "[\\/]+"
    foreach ($part in $parts) {
        if ($ExcludedDirectories -contains $part) {
            return $true
        }
    }
    if (-not $IncludeMT5 -and ($RelativePath -like "FPMarketsPortable*" -or $RelativePath -like "*\FPMarketsPortable*")) {
        return $true
    }
    if ($RelativePath -like "$OutputRoot*" -or $RelativePath -like "$OutputRoot\*") {
        return $true
    }
    return $false
}

function Test-IsExcludedFile {
    param([string]$Name)
    foreach ($pattern in $ExcludedFilePatterns) {
        if ($Name -like $pattern) {
            return $true
        }
    }
    return $false
}

$CopiedFiles = 0
$CopiedBytes = 0L

Get-ChildItem -LiteralPath $ProjectRoot -Recurse -Force | ForEach-Object {
    $relative = $_.FullName.Substring($ProjectRoot.Path.Length).TrimStart("\", "/")
    if (-not $relative) {
        return
    }
    if (Test-IsExcludedDirectory -RelativePath $relative) {
        return
    }

    $target = Join-Path $BundleRoot $relative
    if ($_.PSIsContainer) {
        New-Item -ItemType Directory -Force -Path $target | Out-Null
        return
    }

    if (Test-IsExcludedFile -Name $_.Name) {
        return
    }

    New-Item -ItemType Directory -Force -Path (Split-Path $target -Parent) | Out-Null
    Copy-Item -LiteralPath $_.FullName -Destination $target -Force
    $CopiedFiles += 1
    $CopiedBytes += [int64]$_.Length
}

$StartHere = Join-Path $BundleRoot "START_HERE.txt"
if (-not (Test-Path $StartHere)) {
    @"
START HERE
==========

1. Install Python 3.11.x
2. Run SETUP_ON_NEW_PC.bat or install_dependencies.ps1
3. Set the correct MT5 terminal path in config.json / UI
4. Launch run_app.bat
5. Verify Trained Models, MT5 connection, Python Backtest and MT5 Backtest before Live
"@ | Set-Content -LiteralPath $StartHere -Encoding UTF8
}

if (Test-Path $ZipPath) {
    Remove-Item -LiteralPath $ZipPath -Force
}
Compress-Archive -LiteralPath $BundleRoot -DestinationPath $ZipPath -Force

$SizeMb = [math]::Round((Get-Item $ZipPath).Length / 1MB, 2)
$CopiedMb = [math]::Round($CopiedBytes / 1MB, 2)

Write-Host ""
Write-Host "Deploy bundle created."
Write-Host "  Files copied: $CopiedFiles"
Write-Host "  Uncompressed data: $CopiedMb MB"
Write-Host "  ZIP: $ZipPath"
Write-Host "  ZIP size: $SizeMb MB"
Write-Host ""
Write-Host "On the new PC: unzip it, install Python 3.11, run SETUP_ON_NEW_PC.bat or install_dependencies.ps1, then run run_app.bat."
