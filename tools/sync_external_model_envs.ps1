param(
    [string]$SourceRoot = "D:\MT5_robot\00__Forecasting Plus\.model_envs",
    [string]$TargetRoot = "D:\MT5_robot\017_CatBoost\external_model_envs"
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path -LiteralPath $SourceRoot)) {
    throw "Source root not found: $SourceRoot"
}

New-Item -ItemType Directory -Path $TargetRoot -Force | Out-Null

$envNames = @(
    "chronosx",
    "fincast_tsfm",
    "kronos",
    "moirai_moe",
    "sundial",
    "timemoe",
    "timesfm",
    "tirex"
)

foreach ($envName in $envNames) {
    $sourcePath = Join-Path $SourceRoot $envName
    if (-not (Test-Path -LiteralPath $sourcePath)) {
        Write-Host "Skip missing source: $sourcePath"
        continue
    }

    $targetPath = Join-Path $TargetRoot $envName
    if (Test-Path -LiteralPath $targetPath) {
        Write-Host "Already exists: $targetPath"
        continue
    }

    New-Item -ItemType Junction -Path $targetPath -Target $sourcePath | Out-Null
    Write-Host "Linked: $targetPath -> $sourcePath"
}
