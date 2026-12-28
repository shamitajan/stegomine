#!/usr/bin/env bash
# Install dependencies and build the interface. Safe to run again after an update.
set -euo pipefail
cd "$(dirname "$0")/.."

fail() {
    echo "Setup stopped: $1" >&2
    exit 1
}

command -v python3 >/dev/null || fail "Python was not found. Install Python 3.11 or later."
python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))' ||
    fail "Python 3.11 or later is needed. Found $(python3 --version)."
command -v node >/dev/null || fail "Node.js was not found. Install Node.js 22.15 or later."
command -v npm >/dev/null || fail "npm was not found. It is part of Node.js."
node -e 'const [a, b] = process.versions.node.split(".").map(Number); process.exit(a > 22 || (a === 22 && b >= 15) ? 0 : 1)' ||
    fail "Node.js 22.15 or later is needed. Found $(node --version)."

echo "Installing the Python packages"
python3 -m venv backend/.venv ||
    fail "The Python environment was not created. On Debian or Ubuntu, install python3-venv."
backend/.venv/bin/python -m pip install --quiet --disable-pip-version-check \
    --constraint backend/constraints.txt --editable 'backend[dev]'
echo "Building the interface"
npm --prefix frontend ci --no-fund --no-audit
npm --prefix frontend run build
echo "Ready. Start STEGOMINE with scripts/start.sh"
