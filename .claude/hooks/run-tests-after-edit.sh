#!/usr/bin/env bash

set -euo pipefail

cd "${CLAUDE_PROJECT_DIR:-$(dirname "$0")/../..}"

mkdir -p .claude

if [ -d "tests" ]; then
  echo "[hook] Running tests after file edit..."
  if python3 -m pytest -q; then
    echo "PASS $(date -u +"%Y-%m-%dT%H:%M:%SZ")" > .claude/last-test-status
    exit 0
  else
    echo "FAIL $(date -u +"%Y-%m-%dT%H:%M:%SZ")" > .claude/last-test-status
    exit 1
  fi
else
  echo "[hook] No tests directory found. Skipping."
fi
