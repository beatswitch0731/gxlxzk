param(
    [int]$Port = 8081,
    [int]$LegacyPort = 8000
)

$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $PSScriptRoot
$required = @(
    "server\app.py",
    "server\static\index.html",
    "agent\app.py",
    "storage\schema.sql",
    "storage\data_exchange.db",
    "requirements.txt"
)

$missing = @($required | Where-Object { -not (Test-Path (Join-Path $projectRoot $_)) })
if ($missing.Count -gt 0) {
    Write-Error ("Missing required files: " + ($missing -join ", "))
}

Write-Host "Structure: OK"

foreach ($item in @(
    @{ Name = "Main"; Url = "http://127.0.0.1:$Port/health" },
    @{ Name = "Main agent UI"; Url = "http://127.0.0.1:$Port/agent" },
    @{ Name = "Legacy"; Url = "http://127.0.0.1:$LegacyPort/api/stats" }
)) {
    try {
        $null = Invoke-RestMethod -Uri $item.Url -TimeoutSec 3
        Write-Host "$($item.Name): reachable ($($item.Url))"
    }
    catch {
        Write-Host "$($item.Name): unavailable or stale process ($($item.Url))"
    }
}
