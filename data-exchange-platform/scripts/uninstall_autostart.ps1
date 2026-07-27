$ErrorActionPreference = 'SilentlyContinue'
'DataExchangePlatform-Web','DataExchangePlatform-Scheduler' | ForEach-Object {
    Stop-ScheduledTask -TaskName $_
    Unregister-ScheduledTask -TaskName $_ -Confirm:$false
}
Write-Host 'Platform startup tasks removed.'
