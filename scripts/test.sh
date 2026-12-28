#!/usr/bin/env bash
# Run every check: lint, engine and API tests, interface build and browser tests.
set -euo pipefail
cd "$(dirname "$0")/.."

(cd backend && .venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/pytest -q)
npm --prefix frontend run build
npm --prefix frontend run e2e
