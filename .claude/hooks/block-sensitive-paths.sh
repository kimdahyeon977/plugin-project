#!/usr/bin/env bash

set -euo pipefail

input="$(cat)"

# Try to extract common file path fields from hook JSON.
path="$(echo "$input" | jq -r '
  .tool_input.file_path //
  .tool_input.path //
  .tool_input.notebook_path //
  .tool_input.command //
  empty
')"

if echo "$path" | grep -E '(^|/)\.env($|[./])|\.ssh|id_rsa|id_ed25519|Desktop|Downloads|Library|/Users/|~/' >/dev/null; then
  echo "[hook] Blocked access to sensitive or personal path: $path" >&2
  exit 2
fi

if echo "$path" | grep -E '(^| )\.\./' >/dev/null; then
  echo "[hook] Blocked parent directory access: $path" >&2
  exit 2
fi

exit 0
