#!/bin/bash
# Start the HANDBOOK MCP proxy if needed, then run the reference oracle.
set -euo pipefail

if ! curl -sf http://localhost:8000/health >/dev/null; then
  bash /app/scripts/start.sh --method http --port 8000 > /tmp/mcp.log 2>&1 &
  start_pid=$!
fi

for _ in $(seq 1 90); do
  if curl -sf http://localhost:8000/health >/dev/null; then
    break
  fi
  if [[ -n "${start_pid:-}" ]] && ! kill -0 "$start_pid" 2>/dev/null; then
    echo "MCP proxy exited before becoming healthy" >&2
    tail -40 /tmp/mcp.log >&2 || true
    exit 1
  fi
  sleep 2
done
curl -sf http://localhost:8000/health >/dev/null

cd /app
uv run --package mcp-proxy python /solution/oracle.py
