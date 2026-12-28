# Start STEGOMINE on http://127.0.0.1:8000. Accepts --port.
$ErrorActionPreference = 'Stop'
Push-Location (Join-Path $PSScriptRoot '..\backend')
try {
    if (-not (Test-Path .\.venv\Scripts\python.exe)) {
        Write-Host 'STEGOMINE is not set up yet. Run this first:' -ForegroundColor Red
        Write-Host '  powershell -ExecutionPolicy Bypass -File scripts\setup.ps1'
        exit 1
    }
    & .\.venv\Scripts\python.exe -m stegomine @args
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
