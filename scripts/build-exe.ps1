$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

uv sync --frozen
if ($LASTEXITCODE -ne 0) { throw "Dependency sync failed" }
$python = ".\.venv\Scripts\python.exe"
$version = & $python -c "from calibration_handoff import __version__; from importlib.metadata import version; assert version('calibration-handoff') == __version__; print(__version__)"
if ($LASTEXITCODE -ne 0) { throw "Could not verify package version" }
Write-Host "Building Calibration Handoff v$version"
& $python .\scripts\generate-icon.py
if ($LASTEXITCODE -ne 0) { throw "Icon generation failed" }
& $python -m PyInstaller --noconfirm --clean .\CalibrationHandoff.spec
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller build failed with exit code $LASTEXITCODE"
}

$exe = Get-Item ".\dist\CalibrationHandoff-v$version.exe"
if ($exe.VersionInfo.FileVersion -ne $version -or $exe.VersionInfo.ProductVersion -ne $version) {
    throw "Windows version information does not match v$version"
}
Write-Host "Built: $($exe.FullName)"
