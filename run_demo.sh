#!/bin/bash
# OrbitClean 2.0 — Quick Demo Runner
# Runs every ML component in --demo mode to show the pipeline working.
#
# The demo scripts write synthetic output into data/, which would overwrite the
# committed real Sentinel-2 detections. This script snapshots data/ first and
# restores it afterwards, so running the demo is always safe.

set -e
cd "$(dirname "$0")"

PY="${PYTHON:-}"
if [ -z "$PY" ]; then
  if [ -x .venv/bin/python ]; then PY=.venv/bin/python; else PY=python3; fi
fi

SNAP="data/.demo_snapshot"
rm -rf "$SNAP"; mkdir -p "$SNAP"
cp data/*.json data/*.geojson "$SNAP"/
restore() {
  cp "$SNAP"/* data/
  rm -rf "$SNAP"
  echo ""
  echo "   ✔ data/ restored to its committed state."
}
trap restore EXIT

echo "============================================"
echo "   OrbitClean 2.0 — Team Resonance"
echo "   AWI SpaceTech Hackathon 2026"
echo "   Python: $PY"
echo "============================================"

run() {
  echo ""
  echo "[$1] $2"
  shift 2
  "$PY" "$@"
}

run 1/9 "Satellite Dump Detector (demo mode)"   ml/dump_detector.py --demo
run 2/9 "XGBoost Risk Predictor"                 ml/risk_predictor.py --demo
run 3/9 "Carbon Credit Estimator"                ml/carbon_estimator.py --demo
run 4/9 "Water Risk Analyser"                    ml/water_risk.py --demo
run 5/9 "Anomaly Detector (Isolation Forest)"    ml/anomaly_detector.py --demo
run 6/9 "Waste Forecaster (7-day)"               ml/waste_forecaster.py --demo
run 7/9 "Deterrence ROI Calculator"              ml/deterrence_roi.py --demo
run 8/9 "Route Optimizer (5 zones)"              ml/route_optimizer.py
run 9/9 "Ward Accountability Scorer"             backend/ward_scorer.py

echo ""
echo "============================================"
echo "   All demos complete."
echo ""
echo "   Start the API:      $PY -m uvicorn backend.app:app --reload --port 8000"
echo "   Start the frontend: cd frontend && npm run dev"
echo "   Dashboard:          http://localhost:3000"
echo "   API docs:           http://localhost:8000/docs"
echo "============================================"
