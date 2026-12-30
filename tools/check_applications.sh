#!/usr/bin/env bash
# Run with the core and Bot wheels installed in the active Python environment.
set -euo pipefail
cd "$(dirname "$0")/.."

work=$(mktemp -d /tmp/maple-applications.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
report="$work/applications.xml"
python -m pytest -o addopts= -q --junitxml="$report" \
  tests/test_bot_cli.py tests/test_bot_engine.py \
  tests/autonomy/test_invoice_guardrails.py tests/operations/test_operations_console.py \
  tests/designer/test_server.py tests/connect/test_credentials.py
python tools/check_test_evidence.py applications "$report"

# Exercise the installed console entry point without source-tree imports.
(
  cd "$work"
  unset PYTHONPATH
  answer=$(maple-bot --demo --ask 'What is the returns policy?')
  printf '%s\n' "$answer"
  grep -Fq 'demo.md:1-1' <<< "$answer"
  grep -Fq '30 days' <<< "$answer"
)

export PYTHON
PYTHON=$(command -v python)
(
  cd apps/maple-web
  npm ci --ignore-scripts --no-audit --no-fund --engine-strict
  # npm test builds TypeScript and the extension before running the Web tests.
  npm test
  node --test tests/workflow-parity.mjs
  node tests/browser.mjs
  node tests/design-core.mjs
  node tests/design-web.mjs
)
python -m pytest -o addopts= -q tests/test_workspace_*.py
node apps/maple-web/tests/workspace.mjs
node --test tests/designer/canvas.test.mjs
node tests/designer/browser.mjs
