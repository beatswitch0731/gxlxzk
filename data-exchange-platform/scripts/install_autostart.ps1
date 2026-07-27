$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$PowerShell = (Get-Command powershell.exe).Source
$UserId = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name

function Install-PlatformTask([string]$Name, [string]$ScriptName) {
    if (Get-ScheduledTask -TaskName $Name -ErrorAction SilentlyContinue) {
        Stop-ScheduledTask -TaskName $Name -ErrorAction SilentlyContinue
    }
    $action = New-ScheduledTaskAction -Execute $PowerShell -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$PSScriptRoot\$ScriptName`"" -WorkingDirectory $ProjectRoot
    $trigger = New-ScheduledTaskTrigger -AtLogOn -User $UserId
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 99 -RestartInterval (New-TimeSpan -Minutes 1) -MultipleInstances IgnoreNew
    Register-ScheduledTask -TaskName $Name -Action $action -Trigger $trigger -Settings $settings -Description 'Medical data intelligence platform autostart and recovery' -Force | Out-Null
}

Install-PlatformTask 'DataExchangePlatform-Web' 'run_web.ps1'
Install-PlatformTask 'DataExchangePlatform-Scheduler' 'run_scheduler.ps1'
& "$PSScriptRoot\restart_services.ps1"
Write-Host 'Installed and started DataExchangePlatform-Web and DataExchangePlatform-Scheduler.'
