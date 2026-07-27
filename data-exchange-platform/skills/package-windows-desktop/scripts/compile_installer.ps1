param(
    [string]$Compiler = "",
    [string]$ProjectRoot = ""
)

$ErrorActionPreference = "Stop"
if (-not $ProjectRoot) {
    $ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..\..")).Path
}
if (-not $Compiler) {
    $Compiler = Join-Path $ProjectRoot ".build-tools\NSIS\makensis.exe"
}

$PortableExe = Join-Path $ProjectRoot "dist\GXDataPlatform\GXDataPlatform.exe"
$InstallerScript = Join-Path $ProjectRoot "packaging\GXDataPlatform.nsi"
if (-not (Test-Path -LiteralPath $PortableExe)) {
    throw "Portable build not found: $PortableExe"
}
if (-not (Test-Path -LiteralPath $Compiler)) {
    throw "NSIS compiler not found: $Compiler"
}

Push-Location (Split-Path -Parent $InstallerScript)
try {
    & $Compiler /INPUTCHARSET UTF8 $InstallerScript
    if ($LASTEXITCODE -ne 0) {
        throw "NSIS compiler failed with exit code $LASTEXITCODE"
    }
}
finally {
    Pop-Location
}

$Installer = Join-Path $ProjectRoot "dist\GXDataPlatform-Setup-1.0.4.exe"
$Hash = Get-FileHash -LiteralPath $Installer -Algorithm SHA256
Write-Host "Installer: $Installer"
Write-Host "SHA256:   $($Hash.Hash)"
