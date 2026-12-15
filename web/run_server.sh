#!/usr/bin/env zsh
set -euo pipefail

cd "$(dirname "$0")"
PORT="${PORT:-8000}"
HOST="${HOST:-0.0.0.0}"

exec /Library/Frameworks/Python.framework/Versions/3.14/bin/python3 -m uvicorn backend.server:app --host "$HOST" --port "$PORT"
