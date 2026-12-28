# Install dependencies and build the interface. Safe to run again after an update.
$ErrorActionPreference = 'Stop'

function Stop-Setup([string] $Message) {
    Write-Host "Setup stopped: $Message" -ForegroundColor Red
    exit 1
}

function Invoke-Step([string] $Name, [scriptblock] $Step) {
    Write-Host $Name
    & $Step
    if ($LASTEXITCODE -ne 0) { Stop-Setup "'$Name' failed. The messages above say why." }
}

function Test-Python([string[]] $Command) {
    # Without Python, Windows offers a placeholder that opens the Store and fails.
    # @(...) keeps a single option whole. As a plain string it would be passed letter by letter.
    $program = $Command[0]
    $options = @($Command | Select-Object -Skip 1)
    if (-not (Get-Command $program -ErrorAction SilentlyContinue)) { return $false }
    try {
        & $program @options -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>$null
        return $LASTEXITCODE -eq 0
    } catch {
        return $false
    }
}

# The py launcher comes with the python.org installer. Other installs only provide python.
$python = $null
foreach ($candidate in @('py', '-3'), @('python'), @('python3')) {
    if (Test-Python $candidate) { $python = $candidate; break }
}
if (-not $python) {
    Stop-Setup 'Python 3.11 or later was not found. Install it from https://www.python.org/downloads/'
}
if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
    Stop-Setup 'Node.js was not found. Install version 22.15 or later from https://nodejs.org/'
}
$node = [version] ((& node --version) -replace '^v', '' -replace '-.*$', '')
if ($node -lt [version] '22.15') {
    Stop-Setup "Node.js 22.15 or later is needed. Found $node."
}

Push-Location (Join-Path $PSScriptRoot '..')
try {
    $program = $python[0]
    $options = @($python | Select-Object -Skip 1)
    Invoke-Step 'Creating the Python environment' { & $program @options -m venv backend\.venv }
    Invoke-Step 'Installing the Python packages' {
        & .\backend\.venv\Scripts\python.exe -m pip install --quiet --disable-pip-version-check `
            --constraint backend\constraints.txt --editable 'backend[dev]'
    }
    # npm.cmd works even where the policy blocks npm.ps1.
    Invoke-Step 'Installing the interface packages' {
        & npm.cmd --prefix frontend ci --no-fund --no-audit
    }
    Invoke-Step 'Building the interface' { & npm.cmd --prefix frontend run build }
} finally {
    Pop-Location
}
Write-Host 'Ready. Start STEGOMINE with:'
Write-Host '  powershell -ExecutionPolicy Bypass -File scripts\start.ps1'
