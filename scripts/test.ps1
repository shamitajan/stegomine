# Run every check: lint, engine and API tests, interface build and browser tests.
$ErrorActionPreference = 'Stop'

function Invoke-Step([string] $Name, [scriptblock] $Step) {
    Write-Host $Name
    & $Step
    if ($LASTEXITCODE -ne 0) {
        Write-Host "'$Name' failed." -ForegroundColor Red
        exit 1
    }
}

$python = Join-Path $PSScriptRoot '..\backend\.venv\Scripts\python.exe'
if (-not (Test-Path $python)) {
    Write-Host 'STEGOMINE is not set up yet. Run scripts\setup.ps1 first.' -ForegroundColor Red
    exit 1
}
$python = (Resolve-Path $python).Path

Push-Location (Join-Path $PSScriptRoot '..\backend')
try {
    Invoke-Step 'Checking the Python code' { & $python -m ruff check . }
    Invoke-Step 'Checking the Python formatting' { & $python -m ruff format --check . }
    Invoke-Step 'Testing the engine and API' { & $python -m pytest -q }
    Set-Location ..
    Invoke-Step 'Building the interface' { & npm.cmd --prefix frontend run build }
    Invoke-Step 'Testing in the browser' { & npm.cmd --prefix frontend run e2e }
} finally {
    Pop-Location
}
Write-Host 'Every check passed.'
