#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$PWD/.tools/node/bin:$PWD/.venv/bin:$PATH"
ruff check backend tests scripts
ruff format --check backend tests scripts
python -m pytest -q
cd web
npm run build
if [[ "${1:-}" == "--browser" ]]; then
  ./node_modules/.bin/playwright test
fi
