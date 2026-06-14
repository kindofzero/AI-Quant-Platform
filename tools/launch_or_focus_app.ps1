param(
    [string]$ProjectRoot = "D:\MT5_robot\017_CatBoost",
    [string]$WindowTitle = "AI Quant Platform"
)

$ErrorActionPreference = "Stop"

Add-Type @"
using System;
using System.Runtime.InteropServices;
public static class Win32Window {
    [DllImport("user32.dll")]
    public static extern bool ShowWindowAsync(IntPtr hWnd, int nCmdShow);

    [DllImport("user32.dll")]
    public static extern bool SetForegroundWindow(IntPtr hWnd);
}
"@

function Focus-ExistingWindow {
    param([string]$Title)

    $existing = Get-Process python, pythonw -ErrorAction SilentlyContinue |
        Where-Object { $_.MainWindowTitle -eq $Title -and $_.MainWindowHandle -ne 0 } |
        Select-Object -First 1

    if ($null -eq $existing) {
        return $false
    }

    [Win32Window]::ShowWindowAsync($existing.MainWindowHandle, 9) | Out-Null
    Start-Sleep -Milliseconds 150
    [Win32Window]::SetForegroundWindow($existing.MainWindowHandle) | Out-Null
    return $true
}

function Wait-ForWindowOrProcess {
    param(
        [System.Diagnostics.Process]$Process,
        [string]$Title,
        [int]$Retries = 20,
        [int]$DelayMilliseconds = 750
    )

    for ($i = 0; $i -lt $Retries; $i++) {
        if (Focus-ExistingWindow -Title $Title) {
            return @{
                success = $true
                mode = "focused"
            }
        }
        Start-Sleep -Milliseconds $DelayMilliseconds
        try {
            if ($Process -and $null -eq (Get-Process -Id $Process.Id -ErrorAction SilentlyContinue)) {
                return @{
                    success = $false
                    mode = "exited"
                }
            }
        } catch {
            return @{
                success = $false
                mode = "exited"
            }
        }
    }

    if ($Process -and (Get-Process -Id $Process.Id -ErrorAction SilentlyContinue)) {
        return @{
            success = $true
            mode = "running_without_window_match"
        }
    }

    return @{
        success = $false
        mode = "missing"
    }
}

$pythonw = Get-Command pythonw -ErrorAction SilentlyContinue
$python = Get-Command python -ErrorAction SilentlyContinue

if ($null -eq $pythonw -and $null -eq $python) {
    throw "Python or pythonw not found in PATH."
}

$workdir = Resolve-Path $ProjectRoot
$scriptPath = Join-Path $workdir "main.py"

function Get-ExistingGuiProcess {
    param([string]$ScriptPath)

    $normalizedScript = [string]$ScriptPath
    $candidate = Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
        Where-Object {
            ($_.Name -in @("python.exe", "pythonw.exe", "py.exe")) -and
            ($_.CommandLine -like "*$normalizedScript*" -or $_.CommandLine -like "*main.py*") -and
            ($_.CommandLine -like "*--mode*ui*" -or $_.CommandLine -like "*--mode ui*")
        } |
        Sort-Object CreationDate |
        Select-Object -First 1

    if ($null -eq $candidate) {
        return $null
    }
    return Get-Process -Id $candidate.ProcessId -ErrorAction SilentlyContinue
}

if (Focus-ExistingWindow -Title $WindowTitle) {
    Write-Host "Application window is already open. Focused existing instance."
    exit 0
}

$startingProcess = Get-ExistingGuiProcess -ScriptPath $scriptPath
if ($null -ne $startingProcess) {
    $result = Wait-ForWindowOrProcess -Process $startingProcess -Title $WindowTitle -Retries 24 -DelayMilliseconds 750
    if ($result.success) {
        Write-Host "Application is already starting/running. Reused existing instance."
        exit 0
    }
}

$env:TF_CPP_MIN_LOG_LEVEL = "3"
$env:TF_ENABLE_ONEDNN_OPTS = "0"
$env:AUTOGRAPH_VERBOSITY = "0"
$env:ABSL_LOG_TO_STDERR = "0"

if ($pythonw) {
    $started = Start-Process -FilePath $pythonw.Source -ArgumentList @($scriptPath, "--mode", "ui") -WorkingDirectory $workdir -WindowStyle Hidden -PassThru
    $result = Wait-ForWindowOrProcess -Process $started -Title $WindowTitle
    if ($result.success) {
        if ($result.mode -eq "focused") {
            Write-Host "Started application and focused the window."
        } else {
            Write-Host "Started application process. Window title was not detected yet, but the process is running."
        }
        exit 0
    }
}

if ($python) {
    $started = Start-Process -FilePath $python.Source -ArgumentList @($scriptPath, "--mode", "ui") -WorkingDirectory $workdir -WindowStyle Hidden -PassThru
    $result = Wait-ForWindowOrProcess -Process $started -Title $WindowTitle
    if ($result.success) {
        if ($result.mode -eq "focused") {
            Write-Host "Started application with python and focused the window."
        } else {
            Write-Host "Started application with python. Window title was not detected yet, but the process is running."
        }
        exit 0
    }
}

throw "Application process was started, but the window was not found."
