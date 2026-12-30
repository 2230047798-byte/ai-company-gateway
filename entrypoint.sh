#!/bin/sh
set -e
export AGENT2API_PROXY_HOME="${AGENT2API_PROXY_HOME:-/app/data}"
export AGENT2API_HOST=0.0.0.0
export AGENT2API_PROXY_PORT="${PORT:-3065}"
export AGENT2API_UI_DIR=/app/ui
export AGENT2API_CAPTCHA_ENABLED="${AGENT2API_CAPTCHA_ENABLED:-0}"
mkdir -p "$AGENT2API_PROXY_HOME/logs"
cd /app
./agent2api-server &
GW_PID=$!
python3 /app/bootstrap.py || echo "[entrypoint] bootstrap failed (gateway still running)"
wait $GW_PID
