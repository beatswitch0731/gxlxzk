param(
    [switch]$Legacy,
    [int]$Port = 8081,
    [int]$LegacyPort = 8000,
    [string]$Python = "python"
)

$entry = Join-Path $PSScriptRoot "data-exchange-platform\scripts\dev.ps1"
& $entry -Port $Port -Legacy:$Legacy -LegacyPort $LegacyPort -Python $Python
