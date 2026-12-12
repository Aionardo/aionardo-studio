#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

PY_BIN="${EDITORIAL_PY:-$(command -v python3 || command -v python || echo /opt/homebrew/bin/python3)}"
exec "$PY_BIN" "$ROOT/setup.py" "$@"
