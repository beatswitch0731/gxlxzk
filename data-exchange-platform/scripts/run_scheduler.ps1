$ErrorActionPreference = 'Continue'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Python = 'E:\5e\python\python.exe'
$LogDir = Join-Path $ProjectRoot 'logs'
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$env:INTEL_CRAWL_ON_START = '1'
$env:PYTHONUNBUFFERED = '1'

while ($true) {
    $stamp = Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
    Add-Content -Path (Join-Path $LogDir 'scheduler-supervisor.log') -Value "$stamp starting scheduler worker"
    & $Python -m scheduler.worker 2>&1 |
        Tee-Object -FilePath (Join-Path $LogDir 'scheduler.log') -Append
    $code = $LASTEXITCODE
    $stamp = Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
    Add-Content -Path (Join-Path $LogDir 'scheduler-supervisor.log') -Value "$stamp scheduler exited code=$code; restarting in 5 seconds"
    Start-Sleep -Seconds 5
}
