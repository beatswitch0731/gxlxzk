param(
    [string]$Python = "E:\5e\python\python.exe",
    [switch]$SkipDependencies
)

$ErrorActionPreference = "Stop"
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..\..")).Path
$BuildVenv = Join-Path $ProjectRoot ".build-venv"
$BuildPython = Join-Path $BuildVenv "Scripts\python.exe"
$SeedDir = Join-Path $ProjectRoot "build\desktop-seed"
$DistDir = Join-Path $ProjectRoot "dist"

if (-not (Test-Path -LiteralPath $BuildPython)) {
    & $Python -m venv $BuildVenv
}

if (-not $SkipDependencies) {
    & $BuildPython -m pip install --upgrade pip
    & $BuildPython -m pip install -r (Join-Path $ProjectRoot "requirements.txt") pyinstaller
}

& $BuildPython (Join-Path $PSScriptRoot "prepare_seed.py") `
    --project-root $ProjectRoot `
    --output $SeedDir

Push-Location $ProjectRoot
try {
    & $BuildPython -m PyInstaller --noconfirm --clean (Join-Path $ProjectRoot "packaging\GXDataPlatform.spec")
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller failed with exit code $LASTEXITCODE"
    }

    $PortableDir = Join-Path $DistDir "GXDataPlatform"
    $ZipPath = Join-Path $DistDir "GXDataPlatform-portable.zip"
    if (Test-Path -LiteralPath $ZipPath) {
        Remove-Item -LiteralPath $ZipPath -Force
    }
    Compress-Archive -Path (Join-Path $PortableDir "*") -DestinationPath $ZipPath -CompressionLevel Optimal

    $ExePath = Join-Path $PortableDir "GXDataPlatform.exe"
    $Hash = Get-FileHash -LiteralPath $ExePath -Algorithm SHA256
    Write-Host "Desktop executable: $ExePath"
    Write-Host "Portable archive:   $ZipPath"
    Write-Host "SHA256:             $($Hash.Hash)"
}
finally {
    Pop-Location
}
