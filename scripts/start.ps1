# Start STEGOMINE on http://127.0.0.1:8000. Accepts --port.
$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..\backend')
& .\.venv\Scripts\python.exe -m stegomine @args
exit $LASTEXITCODE
