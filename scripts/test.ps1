# Run every check: lint, engine and API tests, interface build and browser tests.
$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')

function Invoke-Step([scriptblock] $Step) {
    & $Step
    if ($LASTEXITCODE -ne 0) { throw "A check failed: $Step" }
}

Push-Location backend
try {
    Invoke-Step { .\.venv\Scripts\python.exe -m ruff check . }
    Invoke-Step { .\.venv\Scripts\python.exe -m ruff format --check . }
    Invoke-Step { .\.venv\Scripts\python.exe -m pytest -q }
} finally {
    Pop-Location
}
Invoke-Step { npm.cmd --prefix frontend run build }
Invoke-Step { npm.cmd --prefix frontend run e2e }
