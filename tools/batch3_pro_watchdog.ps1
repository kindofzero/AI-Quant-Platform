param(
    [int]$ParentPid,
    [string]$Symbol = "XAUUSD",
    [string]$Timeframe = "M15",
    [string]$Bars = "90000",
    [string]$StartDate = "2021-01-01",
    [string]$EndDate = "2026-01-01",
    [int]$MaxRepairRuns = 3
)

$ErrorActionPreference = "Continue"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$LogDir = Join-Path $Root "research\auto_training"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$WatchLog = Join-Path $LogDir ("batch3_pro_watchdog_{0}.log" -f (Get-Date -Format "yyyyMMdd_HHmmss"))

function Write-WatchLog {
    param([string]$Message)
    $line = "{0} | {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $Message
    Add-Content -Path $WatchLog -Value $line -Encoding UTF8
}

function Get-LatestTurnkeyEvents {
    Get-ChildItem -Path $LogDir -Filter "turnkey_auto_train_*.jsonl" -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime -Descending |
        Select-Object -First 1
}

function Latest-Run-FinishedCleanly {
    $events = Get-LatestTurnkeyEvents
    if ($null -eq $events) {
        return $false
    }
    $tail = Get-Content -Path $events.FullName -Tail 20 -ErrorAction SilentlyContinue
    foreach ($line in $tail) {
        if ($line -match '"kind"\s*:\s*"run_finish"' -and $line -match '"failed"\s*:\s*0') {
            return $true
        }
    }
    return $false
}

Write-WatchLog "Watchdog started | parent_pid=$ParentPid | symbol=$Symbol | timeframe=$Timeframe | period=$StartDate..$EndDate"
try {
    $process = Get-Process -Id $ParentPid -ErrorAction SilentlyContinue
    if ($null -ne $process) {
        Write-WatchLog "Waiting for current trainer process to exit."
        Wait-Process -Id $ParentPid
    } else {
        Write-WatchLog "Parent process already gone; checking latest events."
    }
} catch {
    Write-WatchLog ("Initial wait failed: {0}" -f $_.Exception.Message)
}

if (Latest-Run-FinishedCleanly) {
    Write-WatchLog "Latest run finished cleanly. No repair needed."
    exit 0
}

for ($attempt = 1; $attempt -le $MaxRepairRuns; $attempt++) {
    Write-WatchLog "Starting repair/resume attempt $attempt/$MaxRepairRuns."
    $stdout = Join-Path $LogDir ("batch3_pro_repair_stdout_{0}_{1}.log" -f (Get-Date -Format "yyyyMMdd_HHmmss"), $attempt)
    $stderr = Join-Path $LogDir ("batch3_pro_repair_stderr_{0}_{1}.log" -f (Get-Date -Format "yyyyMMdd_HHmmss"), $attempt)
    $args = @(
        "-3",
        "tools\autonomous_auto_trainer.py",
        "--symbol", $Symbol,
        "--timeframe", $Timeframe,
        "--bars", $Bars,
        "--start-date", $StartDate,
        "--end-date", $EndDate,
        "--include-repair",
        "--include-batch3"
    )
    $repair = Start-Process -FilePath "py" -ArgumentList $args -WorkingDirectory $Root -RedirectStandardOutput $stdout -RedirectStandardError $stderr -WindowStyle Hidden -PassThru
    Write-WatchLog "Repair process started | pid=$($repair.Id) | stdout=$stdout | stderr=$stderr"
    Wait-Process -Id $repair.Id
    if (Latest-Run-FinishedCleanly) {
        Write-WatchLog "Repair/resume finished cleanly."
        exit 0
    }
    Write-WatchLog "Repair/resume attempt $attempt did not finish cleanly."
    Start-Sleep -Seconds 20
}

Write-WatchLog "Watchdog stopped after max repair attempts. Manual check required."
exit 2
