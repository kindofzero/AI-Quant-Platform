$trainingPid = 25244
$guiPid = 3304
$checkIntervalSec = 900
$logFile = "D:\MT5_robot\017_CatBoost\logs\training_shutdown_monitor.log"

function Write-Log($msg) {
    $line = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') | $msg"
    Add-Content -Path $logFile -Value $line
    Write-Host $line
}

Write-Log "Monitor started. Training PID=$trainingPid, GUI PID=$guiPid, interval=${checkIntervalSec}s"

while ($true) {
    Start-Sleep -Seconds $checkIntervalSec
    $running = Get-Process -Id $trainingPid -ErrorAction SilentlyContinue
    if (-not $running) {
        Write-Log "Training process $trainingPid exited. Waiting 60s before shutdown..."
        Start-Sleep -Seconds 60
        Write-Log "Shutting down computer..."
        Stop-Computer -Force
        exit 0
    }
    Write-Log "Training still running (PID $trainingPid)"
}
