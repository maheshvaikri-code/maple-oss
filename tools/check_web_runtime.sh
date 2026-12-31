#!/usr/bin/env bash
# Run after npm ci in apps/maple-web and installing the Playwright browsers.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ "${1:-}" == --help ]]; then
  echo "Run synthetic Web qualification with PostgreSQL 17, Chrome and Playwright. Requires free loopback port 4173."
  exit 0
fi
export PYTHON
PYTHON=$(command -v python)
export PYTHONPATH="$PWD/apps/maple-web:$PWD:$PWD/apps/maple-bot/src${PYTHONPATH:+:$PYTHONPATH}"
python -m pytest -q -o addopts= tests/test_web_runtime_gate.py
cd apps/maple-web
npm run extension
./node_modules/.bin/tsc --noEmit --strict --target es2022 --moduleResolution bundler tests/fleet-consumer.ts
python agent_lab.py --check
node tests/continuity.mjs
python mesh_lab.py --check
python tests/web_qualification.py
node tests/engines.mjs
python tests/fleet_trial.py
