#!/bin/bash
# Start the FastAPI backend (:8000) and Next.js dashboard (:3000) together.
# Ctrl+C stops both.
set -e
cd "$(dirname "$0")/.."

for port in 8000 3000; do
  if lsof -nP -iTCP:$port -sTCP:LISTEN >/dev/null 2>&1; then
    echo "✗ Port $port is already in use:"; lsof -nP -iTCP:$port -sTCP:LISTEN
    echo "  Stop that process (kill <PID>) and re-run."; exit 1
  fi
done

.venv/bin/uvicorn backend.app:app --reload --port 8000 &
BACK=$!
trap 'kill $BACK 2>/dev/null' EXIT INT TERM

echo "→ Backend  http://localhost:8000/docs"
echo "→ Frontend http://localhost:3000"
cd frontend && npm run dev
