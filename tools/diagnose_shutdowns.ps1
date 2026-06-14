param(
    [int]$Days = 30,
    [string]$OutputDir = "logs\shutdown_diagnostics",
    [switch]$OpenReport
)

$ErrorActionPreference = "SilentlyContinue"

function New-DirectoryIfMissing {
    param([string]$Path)
    if (-not (Test-Path -LiteralPath $Path)) {
        New-Item -ItemType Directory -Path $Path -Force | Out-Null
    }
}

function Convert-Event {
    param($Event)
    $record = [ordered]@{
        TimeCreated = $Event.TimeCreated
        Id = $Event.Id
        Provider = $Event.ProviderName
        Level = $Event.LevelDisplayName
        LogName = $Event.LogName
        Message = (($Event.Message -replace "`r", " ") -replace "`n", " ").Trim()
    }
    try {
        $xml = [xml]$Event.ToXml()
        foreach ($data in $xml.Event.EventData.Data) {
            $name = [string]$data.Name
            if ($name) {
                $record[$name] = [string]$data.'#text'
            }
        }
    } catch {}
    [pscustomobject]$record
}

function Get-SystemEvents {
    param([datetime]$StartTime)

    $interestingProviders = @(
        "Microsoft-Windows-Kernel-Power",
        "Microsoft-Windows-WHEA-Logger",
        "Microsoft-Windows-BugCheck",
        "EventLog",
        "User32",
        "Microsoft-Windows-WindowsUpdateClient",
        "Microsoft-Windows-Kernel-Boot",
        "Microsoft-Windows-Kernel-General",
        "Microsoft-Windows-Power-Troubleshooter",
        "Microsoft-Windows-Kernel-Processor-Power",
        "Microsoft-Windows-Ntfs",
        "Disk",
        "stornvme",
        "nvlddmkm",
        "Display"
    )

    $interestingIds = @(1,12,13,18,19,20,37,41,42,55,98,1001,1074,109,172,4101,6005,6006,6008,6009,6013)
    Get-WinEvent -FilterHashtable @{LogName = "System"; StartTime = $StartTime} |
        Where-Object { $_.Id -in $interestingIds -or $_.ProviderName -in $interestingProviders } |
        Sort-Object TimeCreated -Descending |
        ForEach-Object { Convert-Event $_ }
}

function Get-ApplicationEvents {
    param([datetime]$StartTime)
    Get-WinEvent -FilterHashtable @{LogName = "Application"; StartTime = $StartTime} |
        Where-Object { $_.Id -in @(1000,1001,1002,1026,11707,11724) -or $_.LevelDisplayName -in @("Error", "Critical", "Ошибка", "Критический") } |
        Sort-Object TimeCreated -Descending |
        Select-Object -First 300 |
        ForEach-Object { Convert-Event $_ }
}

function Get-RecentCrashClusters {
    param($Events)
    $bootMarkers = @($Events | Where-Object { $_.Id -in @(41,6008) } | Sort-Object TimeCreated -Descending)
    $clusters = @()
    foreach ($marker in $bootMarkers) {
        $windowStart = ([datetime]$marker.TimeCreated).AddMinutes(-10)
        $windowEnd = ([datetime]$marker.TimeCreated).AddMinutes(10)
        $nearby = @($Events | Where-Object {
            ([datetime]$_.TimeCreated) -ge $windowStart -and ([datetime]$_.TimeCreated) -le $windowEnd
        } | Sort-Object TimeCreated)
        $whea = @($nearby | Where-Object { $_.Provider -eq "Microsoft-Windows-WHEA-Logger" })
        $bugcheck = @($nearby | Where-Object { $_.Provider -eq "Microsoft-Windows-BugCheck" -or $_.Id -eq 1001 })
        $gpu = @($nearby | Where-Object { $_.Provider -in @("nvlddmkm", "Display") -or $_.Message -match "nvlddmkm|display driver" })
        $shutdownRequest = @($nearby | Where-Object { $_.Id -eq 1074 })

        $likely = "Unknown"
        if ($whea.Count -gt 0) {
            $likely = "Hardware/WHEA: CPU/cache/voltage/thermal/PSU/BIOS instability"
        } elseif ($bugcheck.Count -gt 0) {
            $likely = "Windows bugcheck/BSOD"
        } elseif ($shutdownRequest.Count -gt 0) {
            $likely = "Planned shutdown/restart request"
        } elseif ($gpu.Count -gt 0) {
            $likely = "GPU driver/hardware instability"
        } elseif ($marker.Id -in @(41,6008)) {
            $likely = "Unexpected power loss or hard reset"
        }

        $clusters += [pscustomobject]@{
            MarkerTime = $marker.TimeCreated
            MarkerId = $marker.Id
            LikelyCause = $likely
            WHEAEvents = $whea.Count
            BugCheckEvents = $bugcheck.Count
            GPUEvents = $gpu.Count
            PlannedShutdownEvents = $shutdownRequest.Count
            NearbyEvents = $nearby.Count
            MarkerMessage = $marker.Message
        }
    }
    $clusters
}

function Get-HardwareSnapshot {
    $os = Get-CimInstance Win32_OperatingSystem
    $computer = Get-CimInstance Win32_ComputerSystem
    $bios = Get-CimInstance Win32_BIOS
    $cpu = Get-CimInstance Win32_Processor
    $gpus = Get-CimInstance Win32_VideoController
    $disks = Get-CimInstance Win32_DiskDrive

    [pscustomobject]@{
        CollectedAt = Get-Date
        LastBootUpTime = $os.LastBootUpTime
        LocalDateTime = $os.LocalDateTime
        WindowsVersion = $os.Caption
        WindowsBuild = $os.BuildNumber
        Computer = "$($computer.Manufacturer) $($computer.Model)"
        TotalMemoryGB = [math]::Round($computer.TotalPhysicalMemory / 1GB, 2)
        BIOS = "$($bios.Manufacturer) $($bios.SMBIOSBIOSVersion)"
        BIOSReleaseDate = $bios.ReleaseDate
        CPU = ($cpu | ForEach-Object { "$($_.Name) | cores=$($_.NumberOfCores) logical=$($_.NumberOfLogicalProcessors)" }) -join "; "
        GPU = ($gpus | ForEach-Object { "$($_.Name) | driver=$($_.DriverVersion)" }) -join "; "
        Disks = ($disks | ForEach-Object { "$($_.Model) | $([math]::Round($_.Size / 1GB, 1))GB" }) -join "; "
    }
}

function Get-PowerSnapshot {
    $powerCfg = @{}
    try { $powerCfg.LastWake = (powercfg /lastwake) -join "`n" } catch {}
    try { $powerCfg.WakeTimers = (powercfg /waketimers) -join "`n" } catch {}
    try { $powerCfg.ActiveScheme = (powercfg /getactivescheme) -join "`n" } catch {}
    [pscustomobject]$powerCfg
}

function Write-TextReport {
    param(
        [string]$Path,
        $Hardware,
        $Power,
        $Clusters,
        $SystemEvents,
        $ApplicationEvents
    )

    $wheaEvents = @($SystemEvents | Where-Object { $_.Provider -eq "Microsoft-Windows-WHEA-Logger" })
    $kernelPower = @($SystemEvents | Where-Object { $_.Provider -eq "Microsoft-Windows-Kernel-Power" -and $_.Id -eq 41 })
    $unexpected = @($SystemEvents | Where-Object { $_.Id -eq 6008 })
    $gpuEvents = @($SystemEvents | Where-Object { $_.Provider -in @("nvlddmkm", "Display") -or $_.Message -match "nvlddmkm|display driver" })
    $planned = @($SystemEvents | Where-Object { $_.Id -eq 1074 })

    $lines = New-Object System.Collections.Generic.List[string]
    $lines.Add("AI Quant shutdown diagnostic report")
    $lines.Add("=" * 72)
    $lines.Add("Collected: $($Hardware.CollectedAt)")
    $lines.Add("Range: last $Days days")
    $lines.Add("")
    $lines.Add("QUICK VERDICT")
    $lines.Add("-" * 72)
    if ($wheaEvents.Count -gt 0) {
        $lines.Add("High-priority finding: WHEA hardware errors were found. Repeated WHEA 18 / Machine Check / Cache Hierarchy usually points to CPU/voltage/thermal/PSU/BIOS/RAM stability, not a normal application crash.")
    } elseif ($kernelPower.Count -gt 0 -or $unexpected.Count -gt 0) {
        $lines.Add("Unexpected power loss / hard reset markers were found, but no WHEA events were found in this window.")
    } else {
        $lines.Add("No Kernel-Power 41 or unexpected shutdown markers were found in this window.")
    }
    if ($gpuEvents.Count -gt 0) {
        $lines.Add("GPU/Display driver events were also found. Treat these as secondary unless they occur immediately before the power loss.")
    }
    $lines.Add("")
    $lines.Add("COUNTS")
    $lines.Add("-" * 72)
    $lines.Add("Kernel-Power 41: $($kernelPower.Count)")
    $lines.Add("Unexpected shutdown 6008: $($unexpected.Count)")
    $lines.Add("WHEA hardware events: $($wheaEvents.Count)")
    $lines.Add("BugCheck/BSOD events: $(@($SystemEvents | Where-Object { $_.Provider -eq 'Microsoft-Windows-BugCheck' -or $_.Id -eq 1001 }).Count)")
    $lines.Add("GPU/Display events: $($gpuEvents.Count)")
    $lines.Add("Planned shutdown/restart 1074: $($planned.Count)")
    $lines.Add("")
    $lines.Add("RECENT CRASH CLUSTERS")
    $lines.Add("-" * 72)
    foreach ($cluster in @($Clusters | Select-Object -First 20)) {
        $lines.Add("$($cluster.MarkerTime) | marker=$($cluster.MarkerId) | likely=$($cluster.LikelyCause) | WHEA=$($cluster.WHEAEvents) | BugCheck=$($cluster.BugCheckEvents) | GPU=$($cluster.GPUEvents) | planned=$($cluster.PlannedShutdownEvents)")
    }
    $lines.Add("")
    $lines.Add("HARDWARE")
    $lines.Add("-" * 72)
    $Hardware.PSObject.Properties | ForEach-Object { $lines.Add("$($_.Name): $($_.Value)") }
    $lines.Add("")
    $lines.Add("POWERCFG")
    $lines.Add("-" * 72)
    $Power.PSObject.Properties | ForEach-Object { $lines.Add("$($_.Name):"); $lines.Add([string]$_.Value); $lines.Add("") }
    $lines.Add("")
    $lines.Add("LATEST WHEA EVENTS")
    $lines.Add("-" * 72)
    foreach ($event in @($wheaEvents | Select-Object -First 20)) {
        $lines.Add("$($event.TimeCreated) | id=$($event.Id) | $($event.Message)")
    }
    $lines.Add("")
    $lines.Add("LATEST SYSTEM EVENTS")
    $lines.Add("-" * 72)
    foreach ($event in @($SystemEvents | Select-Object -First 80)) {
        $lines.Add("$($event.TimeCreated) | id=$($event.Id) | provider=$($event.Provider) | $($event.Message)")
    }
    $lines.Add("")
    $lines.Add("LATEST APPLICATION ERRORS")
    $lines.Add("-" * 72)
    foreach ($event in @($ApplicationEvents | Select-Object -First 40)) {
        $lines.Add("$($event.TimeCreated) | id=$($event.Id) | provider=$($event.Provider) | $($event.Message)")
    }

    $lines | Set-Content -LiteralPath $Path -Encoding UTF8
}

$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$targetDir = if ([System.IO.Path]::IsPathRooted($OutputDir)) { $OutputDir } else { Join-Path $root $OutputDir }
New-DirectoryIfMissing $targetDir

$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$startTime = (Get-Date).AddDays(-1 * [math]::Abs($Days))

$hardware = Get-HardwareSnapshot
$power = Get-PowerSnapshot
$systemEvents = @(Get-SystemEvents -StartTime $startTime)
$applicationEvents = @(Get-ApplicationEvents -StartTime $startTime)
$clusters = @(Get-RecentCrashClusters -Events $systemEvents)

$summaryPath = Join-Path $targetDir "shutdown_diagnostic_$stamp.txt"
$jsonPath = Join-Path $targetDir "shutdown_diagnostic_$stamp.json"
$systemCsvPath = Join-Path $targetDir "system_events_$stamp.csv"
$appCsvPath = Join-Path $targetDir "application_events_$stamp.csv"

Write-TextReport -Path $summaryPath -Hardware $hardware -Power $power -Clusters $clusters -SystemEvents $systemEvents -ApplicationEvents $applicationEvents

[pscustomobject]@{
    CollectedAt = Get-Date
    Days = $Days
    Hardware = $hardware
    Power = $power
    CrashClusters = $clusters
    SystemEvents = $systemEvents
    ApplicationEvents = $applicationEvents
} | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath $jsonPath -Encoding UTF8

$systemEvents | Export-Csv -LiteralPath $systemCsvPath -NoTypeInformation -Encoding UTF8
$applicationEvents | Export-Csv -LiteralPath $appCsvPath -NoTypeInformation -Encoding UTF8

Write-Host "Report: $summaryPath"
Write-Host "JSON:   $jsonPath"
Write-Host "System CSV: $systemCsvPath"
Write-Host "Application CSV: $appCsvPath"

if ($OpenReport) {
    Invoke-Item $summaryPath
}
