<#
Monitors AI Quant training jobs and shuts down the PC 60 seconds after training fully finishes.

Usage from project root:
  powershell -ExecutionPolicy Bypass -File .\shutdown_after_training.ps1

Optional:
  powershell -ExecutionPolicy Bypass -File .\shutdown_after_training.ps1 -PollSeconds 15 -ShutdownDelaySeconds 60
#>

param(
    [int]$PollSeconds = 15,
    [int]$ShutdownDelaySeconds = 60,
    [switch]$ForceShutdown
)

$ErrorActionPreference = "SilentlyContinue"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$JobsRoot = Join-Path $ProjectRoot ".runtime\jobs"
$TrainingModes = @("train-stack", "train-manifest", "build-training-dataset", "train_stack")
$TrainingNamePatterns = @("train_stack_*", "train_manifest_*", "build_training_dataset_*")

function Write-Log($Message) {
    $ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    Write-Host "[$ts] $Message"
}

function Get-TrainingProcesses {
    Get-CimInstance Win32_Process |
        Where-Object {
            $_.Name -in @("python.exe", "pythonw.exe") -and
            $_.CommandLine -and
            $_.CommandLine.Contains($ProjectRoot) -and
            (
                $_.CommandLine.Contains("--mode train-stack") -or
                $_.CommandLine.Contains("--mode train-manifest") -or
                $_.CommandLine.Contains("--mode build-training-dataset") -or
                $_.CommandLine.Contains("training_run") -or
                $_.CommandLine.Contains("train_stack")
            )
        } |
        Select-Object ProcessId, Name, CommandLine
}

function Get-LatestTrainingJobBase {
    if (-not (Test-Path $JobsRoot)) { return $null }

    $files = @()
    foreach ($pattern in $TrainingNamePatterns) {
        $files += Get-ChildItem $JobsRoot -Filter $pattern -File
    }

    $latest = $files |
        Where-Object { $_.Name -match "\.(jsonl|json)$" } |
        Sort-Object LastWriteTime -Descending |
        Select-Object -First 1

    if (-not $latest) { return $null }

    $name = $latest.Name
    $base = $name -replace "_result\.json$", "" -replace "_request\.json$", "" -replace "\.jsonl$", "" -replace "\.json$", ""
    return $base
}

function Get-JobStatus($JobBase) {
    if (-not $JobBase) { return "no_training_job_found" }

    $resultPath = Join-Path $JobsRoot "$JobBase`_result.json"
    $requestPath = Join-Path $JobsRoot "$JobBase`_request.json"
    $jsonPath = Join-Path $JobsRoot "$JobBase.json"
    $jsonlPath = Join-Path $JobsRoot "$JobBase.jsonl"

    if (Test-Path $resultPath) {
        try {
            $result = Get-Content $resultPath -Raw | ConvertFrom-Json
            if ($result.status) { return [string]$result.status }
            return "finished"
        } catch {
            return "result_unreadable"
        }
    }

    foreach ($path in @($requestPath, $jsonPath)) {
        if (Test-Path $path) {
            try {
                $request = Get-Content $path -Raw | ConvertFrom-Json
                if ($request.status) { return [string]$request.status }
            } catch {}
        }
    }

    if (Test-Path $jsonlPath) {
        $age = ((Get-Date) - (Get-Item $jsonlPath).LastWriteTime).TotalMinutes
        return "running_or_stalled_log_age_$([math]::Round($age, 1))m"
    }

    return "unknown"
}

function Test-TrainingFullyFinished {
    $processes = @(Get-TrainingProcesses)
    if ($processes.Count -gt 0) {
        return @{ Done = $false; Reason = "training_process_active:$($processes.Count)" }
    }

    $jobBase = Get-LatestTrainingJobBase
    $status = Get-JobStatus $jobBase

    if ($status -in @("finished", "failed", "cancelled", "unsupported_kind", "needs_manifest", "unsupported_training_mode")) {
        return @{ Done = $true; Reason = "latest_job=$jobBase status=$status" }
    }

    return @{ Done = $false; Reason = "latest_job=$jobBase status=$status" }
}

Write-Log "Monitoring training in: $ProjectRoot"
Write-Log "Jobs folder: $JobsRoot"
Write-Log "Poll interval: $PollSeconds sec; shutdown delay after finish: $ShutdownDelaySeconds sec"
Write-Log "Press Ctrl+C to cancel."

while ($true) {
    $state = Test-TrainingFullyFinished
    Write-Log $state.Reason

    if ($state.Done) {
        Write-Log "Training is fully finished. Waiting $ShutdownDelaySeconds seconds before shutdown..."
        Start-Sleep -Seconds $ShutdownDelaySeconds

        Write-Log "Shutting down computer now."
        if ($ForceShutdown) {
            shutdown.exe /s /f /t 0
        } else {
            shutdown.exe /s /t 0
        }
        break
    }

    Start-Sleep -Seconds $PollSeconds
}
