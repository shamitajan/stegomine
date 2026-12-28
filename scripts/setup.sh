#!/usr/bin/env bash
# Install dependencies and build the interface.
set -euo pipefail
cd "$(dirname "$0")/.."

python3 -m venv backend/.venv
backend/.venv/bin/python -m pip install --quiet --editable 'backend[dev]'
npm --prefix frontend ci
npm --prefix frontend run build
echo "Ready. Start STEGOMINE with scripts/start.sh"
