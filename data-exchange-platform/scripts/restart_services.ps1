$ErrorActionPreference = 'Stop'
$taskNames = 'DataExchangePlatform-Web','DataExchangePlatform-Scheduler'
$taskNames | ForEach-Object { Stop-ScheduledTask -TaskName $_ -ErrorAction SilentlyContinue }

$projectRoot = 'E:\1work\data-exchange-platform'
$targets = Get-CimInstance Win32_Process | Where-Object {
    $_.ProcessId -ne $PID -and $_.CommandLine -and (
        $_.CommandLine.Contains("$projectRoot\scripts\run_web.ps1") -or
        $_.CommandLine.Contains("$projectRoot\scripts\run_scheduler.ps1") -or
        ($_.CommandLine.Contains('server.app:app') -and $_.CommandLine.Contains('--port 8081')) -or
        $_.CommandLine.Contains('-m scheduler.worker')
    )
}
$targets | ForEach-Object {
    Write-Host "Stopping platform process $($_.ProcessId): $($_.Name)"
    Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
}
Start-Sleep -Seconds 2
$taskNames | ForEach-Object { Start-ScheduledTask -TaskName $_ }
Write-Host 'Platform web and scheduler restarted as single instances.'
