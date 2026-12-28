#!/usr/bin/env bash
# Start STEGOMINE on http://127.0.0.1:8000. Accepts --port.
set -euo pipefail
cd "$(dirname "$0")/../backend"
exec .venv/bin/python -m stegomine "$@"
