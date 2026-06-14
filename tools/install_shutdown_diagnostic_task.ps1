param(
    [string]$TaskName = "AIQuantShutdownDiagnostics",
    [int]$Days = 30
)

$ErrorActionPreference = "Stop"

$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$diagnosticScript = Join-Path $root "tools\diagnose_shutdowns.ps1"

if (-not (Test-Path -LiteralPath $diagnosticScript)) {
    throw "Diagnostic script not found: $diagnosticScript"
}

$pwsh = (Get-Command powershell.exe).Source
$arguments = "-NoProfile -ExecutionPolicy Bypass -File `"$diagnosticScript`" -Days $Days"

$action = New-ScheduledTaskAction -Execute $pwsh -Argument $arguments -WorkingDirectory $root
$trigger = New-ScheduledTaskTrigger -AtLogOn
$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -MultipleInstances IgnoreNew

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $action `
    -Trigger $trigger `
    -Settings $settings `
    -Description "Collects Windows shutdown/crash diagnostics for AI Quant workstation after user logon." `
    -Force | Out-Null

Write-Host "Installed scheduled task: $TaskName"
Write-Host "It will run at user logon and write reports to: $(Join-Path $root 'logs\shutdown_diagnostics')"
