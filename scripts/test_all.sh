#!/bin/bash
# Full test gate: backend pytest + frontend typecheck, lint, unit tests, build.
set -e
cd "$(dirname "$0")/.."

echo "━━ Backend tests (pytest) ━━"
.venv/bin/python -m pytest

echo "━━ Frontend typecheck ━━"
(cd frontend && npx tsc --noEmit)

echo "━━ Frontend lint ━━"
(cd frontend && npx eslint src --max-warnings 20)

echo "━━ Frontend unit tests (vitest) ━━"
(cd frontend && npm test --silent)

if [ "${SKIP_BUILD:-0}" != "1" ]; then
  echo "━━ Frontend production build ━━"
  (cd frontend && npm run build >/dev/null && echo "build ok")
fi

echo "✔ All checks passed"
