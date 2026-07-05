#!/usr/bin/env bash
# Build submission.zip containing exactly what the hackathon asks for:
#   src/ (the plugin), README.md, logs/ (raw AI conversation logs).
# Sandbox material (problems/, data/, .claude/, tests/, .venv/) stays out.
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -d logs ] || [ -z "$(ls -A logs 2>/dev/null | grep -v '^\.gitkeep$' || true)" ]; then
  echo "[package] WARNING: logs/ is empty — the submission requires raw AI session logs." >&2
fi

rm -f submission.zip
zip -qr submission.zip src README.md logs \
  -x 'src/__pycache__/*' -x 'src/*/__pycache__/*' -x 'src/*/*/__pycache__/*' -x '*.pyc'
echo "[package] wrote submission.zip:"
unzip -l submission.zip | tail -3
