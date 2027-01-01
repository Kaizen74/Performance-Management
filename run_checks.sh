#!/bin/bash
# run_checks.sh — run everything; exit non-zero on any failure.
# Usage: ./run_checks.sh          (backend + frontend)
#        ./run_checks.sh backend  (backend only)
set -e
cd "$(dirname "$0")"

echo "1/4 Scoring control tests (cases with known answers)..."
python -m pytest tests/test_scoring_controls.py -q

echo "2/4 Backend test suite (no API key needed)..."
python -m pytest tests/ -q --ignore=tests/test_scoring_controls.py

if [ "$1" != "backend" ]; then
  echo "3/4 Frontend type check..."
  (cd frontend && npx tsc --noEmit)

  echo "4/4 Frontend production build..."
  (cd frontend && npm run build --silent)
else
  echo "3/4 + 4/4 skipped (backend-only mode)"
fi

echo "ALL CHECKS PASSED ✅"
