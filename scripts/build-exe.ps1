$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

uv sync --frozen
uv run python .\scripts\generate-icon.py
uv run pyinstaller --noconfirm --clean .\CalibrationHandoff.spec
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller build failed with exit code $LASTEXITCODE"
}

Write-Host ""
Write-Host "Built: $((Resolve-Path .\dist\CalibrationHandoff.exe).Path)"
