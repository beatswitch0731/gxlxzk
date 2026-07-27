param(
    [int]$Port = 8081,
    [switch]$Legacy,
    [int]$LegacyPort = 8000,
    [string]$Python = "python"
)

$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $PSScriptRoot
$workspaceRoot = Split-Path -Parent $projectRoot

if (-not (Get-Command $Python -ErrorAction SilentlyContinue)) {
    $workspacePython = "E:\5e\python\python.exe"
    if ($Python -eq "python" -and (Test-Path $workspacePython)) {
        $Python = $workspacePython
    }
    else {
        throw "Python executable not found: $Python"
    }
}

function Start-SiteProcess {
    param(
        [string]$Name,
        [string]$WorkingDirectory,
        [string[]]$Arguments
    )

    $process = Start-Process `
        -FilePath $Python `
        -ArgumentList $Arguments `
        -WorkingDirectory $WorkingDirectory `
        -WindowStyle Hidden `
        -PassThru
    Write-Host "$Name started (PID $($process.Id))."
}

Start-SiteProcess `
    -Name "Main platform" `
    -WorkingDirectory $projectRoot `
    -Arguments @("-m", "uvicorn", "server.app:app", "--host", "127.0.0.1", "--port", "$Port", "--reload")

if ($Legacy) {
    $legacyRoot = Join-Path $workspaceRoot "data-exchange-hub"
    if (-not (Test-Path (Join-Path $legacyRoot "backend\main.py"))) {
        throw "Legacy project not found: $legacyRoot"
    }
    Start-SiteProcess `
        -Name "Legacy operations console" `
        -WorkingDirectory (Join-Path $legacyRoot "backend") `
        -Arguments @("-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "$LegacyPort", "--reload")
}

Write-Host "Main site:   http://127.0.0.1:$Port/"
if ($Legacy) {
    Write-Host "Legacy site: http://127.0.0.1:$LegacyPort/"
}
