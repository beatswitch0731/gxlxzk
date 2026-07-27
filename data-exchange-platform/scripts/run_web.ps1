$ErrorActionPreference = 'Continue'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Python = 'E:\5e\python\python.exe'
$LogDir = Join-Path $ProjectRoot 'logs'
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$env:ENABLE_SCHEDULER = '0'
$env:PYTHONUNBUFFERED = '1'

while ($true) {
    $stamp = Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
    Add-Content -Path (Join-Path $LogDir 'web-supervisor.log') -Value "$stamp starting web process"
    & $Python -m uvicorn server.app:app --host 127.0.0.1 --port 8081 2>&1 |
        Tee-Object -FilePath (Join-Path $LogDir 'web.log') -Append
    $code = $LASTEXITCODE
    $stamp = Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
    Add-Content -Path (Join-Path $LogDir 'web-supervisor.log') -Value "$stamp web exited code=$code; restarting in 5 seconds"
    Start-Sleep -Seconds 5
}
