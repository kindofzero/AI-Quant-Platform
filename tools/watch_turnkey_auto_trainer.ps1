param(
    [int]$PidToWatch = 0,
    [string]$WorkingDirectory = "D:\MT5_robot\017_CatBoost",
    [int]$CheckSeconds = 120
)

$ErrorActionPreference = "SilentlyContinue"
Set-Location -LiteralPath $WorkingDirectory
$restartCount = 0
$maxRestarts = 3
$lastCpu = $null
$staleHits = 0

function Get-LatestRunFinished {
    $events = Get-ChildItem -LiteralPath ".\research\auto_training" -Filter "turnkey_auto_train_*.jsonl" |
        Sort-Object LastWriteTime -Descending |
        Select-Object -First 1
    if (-not $events) { return $false }
    return [bool](Select-String -LiteralPath $events.FullName -Pattern '"kind": "run_finish"' -Quiet)
}

function Start-TurnkeyRunner {
    $python = (Get-Command python).Source
    $args = @(
        "tools\autonomous_auto_trainer.py",
        "--include-repair",
        "--include-resume-queue",
        "--include-batch2"
    )
    $process = Start-Process -FilePath $python -ArgumentList $args -WorkingDirectory $WorkingDirectory -WindowStyle Hidden -PassThru
    return $process.Id
}

while ($true) {
    Start-Sleep -Seconds $CheckSeconds
    if (Get-LatestRunFinished) {
        break
    }
    $process = $null
    if ($PidToWatch -gt 0) {
        $process = Get-Process -Id $PidToWatch
    }
    if ($process) {
        $latestLog = Get-ChildItem -LiteralPath ".\research\auto_training" -Filter "turnkey_auto_train_*.log" |
            Sort-Object LastWriteTime -Descending |
            Select-Object -First 1
        if ($latestLog -and $null -ne $lastCpu) {
            $cpuDelta = [double]$process.CPU - [double]$lastCpu
            $logAgeMinutes = ((Get-Date) - $latestLog.LastWriteTime).TotalMinutes
            if ($logAgeMinutes -ge 45 -and $cpuDelta -lt 1.0) {
                $staleHits += 1
            } else {
                $staleHits = 0
            }
            if ($staleHits -ge 2) {
                Stop-Process -Id $PidToWatch -Force
                Start-Sleep -Seconds 5
                $process = $null
                $staleHits = 0
                $lastCpu = $null
            }
        }
        if ($process) {
            $lastCpu = [double]$process.CPU
            continue
        }
    }
    if ($restartCount -ge $maxRestarts) {
        break
    }
    $restartCount += 1
    $PidToWatch = Start-TurnkeyRunner
}
