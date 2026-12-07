"""Property tests for the standalone ML modules used by the API."""

import json
import os

import pytest

from ml.carbon_estimator import estimate_dump_carbon
from ml.deterrence_roi import INTERVENTIONS, classify_site_size, compute_roi, rank_interventions_for_site
from ml.volume_estimator import estimate as vol_estimate
from ml.water_risk import compute_contamination_radius

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(name):
    with open(os.path.join(ROOT, "data", name)) as f:
        return json.load(f)


# ── carbon ────────────────────────────────────────────────────────────────

def test_carbon_scales_with_area():
    small = estimate_dump_carbon(50, waste_type="Mixed")
    big = estimate_dump_carbon(500, waste_type="Mixed")
    assert big["co2_eq_tonnes"] > small["co2_eq_tonnes"] >= 0
    assert big["carbon_credit_inr"] > small["carbon_credit_inr"]


@pytest.mark.parametrize("wt", ["Mixed", "Wet", "Dry", "Hazardous", "Unknown-type"])
def test_carbon_handles_waste_types(wt):
    r = estimate_dump_carbon(100, waste_type=wt)
    assert r["co2_eq_tonnes"] >= 0


# ── deterrence ROI ────────────────────────────────────────────────────────

@pytest.mark.parametrize("area,size", [(10, "Small"), (49.9, "Small"), (50, "Medium"), (200, "Medium"), (201, "Large")])
def test_site_size_boundaries(area, size):
    assert classify_site_size(area) == size


def test_roi_math():
    intv = INTERVENTIONS[1]
    r = compute_roi(intv, "Medium", 18_000)
    assert r["annual_cleanups_after"] < r["annual_cleanups_before"]
    assert r["net_roi_inr"] == r["lifetime_savings_inr"] - intv["cost_inr"]
    assert r["payback_weeks"] > 0


def test_rank_interventions_sorted_by_roi():
    f = {"properties": {"id": "X", "area_sqm": 150, "risk_score": 0.9}}
    r = rank_interventions_for_site(f)
    ratios = [o["roi_ratio"] for o in r["all_options"]]
    assert ratios == sorted(ratios, reverse=True)
    assert r["best_option"] == r["all_options"][0]


# ── volume / water ────────────────────────────────────────────────────────

def test_volume_estimate_positive_and_monotonic():
    small, big = vol_estimate(50, "Mixed"), vol_estimate(500, "Mixed")
    assert small["volume_m3"] > 0
    assert big["volume_m3"] > small["volume_m3"]


def test_contamination_radius_grows_with_area():
    assert compute_contamination_radius(1000, "Mixed") >= compute_contamination_radius(10, "Mixed") > 0


# ── committed data integrity ──────────────────────────────────────────────

def test_detected_dumps_are_the_real_s2_detections():
    """Guards against run_demo.sh overwriting real detections with demo output."""
    gj = load("detected_dumps.geojson")
    assert len(gj["features"]) == 48
    assert all(f["properties"]["id"].startswith("S2-DUMP-") for f in gj["features"])


def test_risk_grid_has_552_cells_in_range():
    gj = load("risk_grid_predicted.geojson")
    assert len(gj["features"]) == 552
    assert all(0 <= f["properties"]["risk_score"] <= 1 for f in gj["features"])


def test_ground_truth_matches_satellite_cluster():
    from backend.insights import haversine_m
    dumps = load("detected_dumps.geojson")["features"]
    for lat, lon in [(13.056306, 77.62965), (13.056467, 77.629216)]:
        nearest = min(haversine_m(lat, lon, f["geometry"]["coordinates"][1], f["geometry"]["coordinates"][0])
                      for f in dumps)
        assert nearest < 100
