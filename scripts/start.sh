#!/usr/bin/env bash
# Start STEGOMINE on http://127.0.0.1:8000. Accepts --port.
set -euo pipefail
cd "$(dirname "$0")/../backend"
if [ ! -x .venv/bin/python ]; then
    echo "STEGOMINE is not set up yet. Run scripts/setup.sh first." >&2
    exit 1
fi
exec .venv/bin/python -m stegomine "$@"
