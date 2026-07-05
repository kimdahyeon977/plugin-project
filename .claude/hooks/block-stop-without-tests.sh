#!/usr/bin/env bash

set -euo pipefail

cd "${CLAUDE_PROJECT_DIR:-$(dirname "$0")/../..}"

status_file=".claude/last-test-status"

if [ ! -f "$status_file" ]; then
  echo "[hook] No test status found. Run tests before final response." >&2
  exit 2
fi

if ! grep -q "^PASS" "$status_file"; then
  echo "[hook] Tests have not passed. Do not finalize. Explain failure and fix relevant scope." >&2
  exit 2
fi

exit 0
