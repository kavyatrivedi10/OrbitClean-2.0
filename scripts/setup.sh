#!/bin/bash
# One-time setup: Python venv (.venv) + frontend node_modules.
set -e
cd "$(dirname "$0")/.."

PY="${PYTHON:-}"
if [ -z "$PY" ]; then
  for c in python3.12 python3.13 python3.11 python3; do
    if command -v "$c" >/dev/null 2>&1; then PY="$c"; break; fi
  done
fi
echo "→ Using $($PY --version) ($PY)"

if [ ! -x .venv/bin/python ]; then
  "$PY" -m venv .venv
fi
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q -r requirements-core.txt

# Sanity check: scikit-learn needs a scipy build that loads on this OS.
if ! .venv/bin/python -c "import sklearn.ensemble, xgboost" 2>/dev/null; then
  echo "✗ scikit-learn/xgboost failed to import. Recreate the venv with Python 3.12+:"
  echo "    rm -rf .venv && PYTHON=python3.12 scripts/setup.sh"
  exit 1
fi

(cd frontend && npm install --no-audit --no-fund)
echo "✔ Setup complete. Start everything with: scripts/start.sh"
