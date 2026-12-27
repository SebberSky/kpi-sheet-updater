#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
set -a
# Jenkins injects env. Local runs may source files if present.
if [[ -f "${HOME}/.cursor/secrets/newrelic.env" ]]; then
  # shellcheck disable=SC1091
  source "${HOME}/.cursor/secrets/newrelic.env"
fi
if [[ -f "${HOME}/.cursor/secrets/kpi-sheet.env" ]]; then
  # shellcheck disable=SC1091
  source "${HOME}/.cursor/secrets/kpi-sheet.env"
fi
set +a
PYTHON="${ROOT}/.venv/bin/python"
if [[ ! -x "$PYTHON" ]]; then
  PYTHON="python3"
fi
exec "$PYTHON" cli.py --month auto "$@"
