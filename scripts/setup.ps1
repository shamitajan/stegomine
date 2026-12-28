# Install dependencies and build the interface.
$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')

function Invoke-Step([scriptblock] $Step) {
    & $Step
    if ($LASTEXITCODE -ne 0) { throw "Setup stopped because a command failed: $Step" }
}

# The py launcher comes with the python.org installer. Other installs only provide python.
if (Get-Command py -ErrorAction SilentlyContinue) {
    Invoke-Step { py -3 -m venv backend\.venv }
} else {
    Invoke-Step { python -m venv backend\.venv }
}
Invoke-Step { .\backend\.venv\Scripts\python.exe -m pip install --quiet --editable 'backend[dev]' }
Invoke-Step { npm.cmd --prefix frontend ci }
Invoke-Step { npm.cmd --prefix frontend run build }
Write-Host 'Ready. Start STEGOMINE with scripts\start.ps1'
