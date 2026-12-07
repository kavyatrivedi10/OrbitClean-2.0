"""Unit tests for the decision-intelligence layer (backend/insights.py)."""

import itertools
from datetime import date

import pytest

from backend.insights import (
    BUDGET_STEP_INR,
    PRIORITY_WEIGHTS,
    _site_options,
    build_briefing,
    compute_priority_queue,
    find_emerging_hotspots,
    flatten_dumps,
    haversine_m,
    optimize_budget,
)

TODAY = date(2026, 3, 22)


def dump(i, **kw):
    base = {
        "id": f"D{i}", "name": f"Dump {i}", "status": "Active", "lat": 13.05 + i * 0.001,
        "lon": 77.62, "risk_score": 0.5, "recurrence_risk": 0.5, "water_risk": "Low",
        "area_sqm": 100, "detected_date": "2026-03-20", "carbon_co2_eq_tonnes": 1.0,
        "cctv_coverage": False,
    }
    base.update(kw)
    return base


# ── helpers ────────────────────────────────────────────────────────────────

def test_haversine_known_distance():
    # 0.001° latitude ≈ 111 m
    assert haversine_m(13.0, 77.6, 13.001, 77.6) == pytest.approx(111.2, abs=0.5)
    assert haversine_m(13.0, 77.6, 13.0, 77.6) == 0


def test_flatten_dumps_swaps_geojson_order():
    f = {"type": "Feature", "properties": {"id": "X"}, "geometry": {"type": "Point", "coordinates": [77.6, 13.0]}}
    (d,) = flatten_dumps([f])
    assert d["lat"] == 13.0 and d["lon"] == 77.6 and d["id"] == "X"


# ── priority queue ─────────────────────────────────────────────────────────

def test_priority_weights_sum_to_one():
    assert sum(PRIORITY_WEIGHTS.values()) == pytest.approx(1.0)


def test_priority_empty_and_resolved_only():
    assert compute_priority_queue([], today=TODAY) == []
    assert compute_priority_queue([dump(1, status="Resolved")], today=TODAY) == []


def test_priority_ranks_riskier_site_first():
    q = compute_priority_queue([dump(1, risk_score=0.2), dump(2, risk_score=0.95)], today=TODAY)
    assert [x["dump_id"] for x in q] == ["D2", "D1"]
    assert [x["rank"] for x in q] == [1, 2]


def test_priority_score_bounds_and_contributions_add_up():
    worst = dump(1, risk_score=1, recurrence_risk=1, water_risk="High", detected_date="2026-01-01")
    q = compute_priority_queue([worst], community_reports={"D1": 10}, today=TODAY)
    assert q[0]["priority_score"] == pytest.approx(100.0)
    assert sum(q[0]["contributions"].values()) == pytest.approx(q[0]["priority_score"], abs=0.2)
    assert q[0]["tier"] == "P1" and q[0]["sla_hours"] == 24
    assert any("Community-verified" in r for r in q[0]["reasons"])


def test_priority_tiers():
    low = dump(1, risk_score=0, recurrence_risk=0, area_sqm=1)
    q = compute_priority_queue([low, dump(2, area_sqm=1000)], today=TODAY)
    tiers = {x["dump_id"]: x["tier"] for x in q}
    assert tiers["D1"] == "P3"


def test_priority_water_risk_raises_score():
    a = compute_priority_queue([dump(1, water_risk="Low")], today=TODAY)[0]["priority_score"]
    b = compute_priority_queue([dump(1, water_risk="High")], today=TODAY)[0]["priority_score"]
    assert b > a


def test_priority_community_reports_capped():
    a = compute_priority_queue([dump(1)], {"D1": 3}, today=TODAY)[0]
    b = compute_priority_queue([dump(1)], {"D1": 30}, today=TODAY)[0]
    assert a["priority_score"] == b["priority_score"]


def test_priority_bad_date_is_tolerated():
    q = compute_priority_queue([dump(1, detected_date="not-a-date")], today=TODAY)
    assert q[0]["age_days"] == 0


# ── budget optimiser ───────────────────────────────────────────────────────

def brute_force(dumps, budget):
    opts = [[None] + _site_options(d) for d in dumps]
    best = 0.0
    for combo in itertools.product(*opts):
        cost = sum(o["cost_inr"] for o in combo if o)
        if cost <= budget:
            best = max(best, sum(o["benefit"] for o in combo if o))
    return best


@pytest.mark.parametrize("budget", [0, 5_000, 30_000, 60_000, 95_000, 140_000, 1_000_000])
def test_knapsack_matches_brute_force(budget):
    dumps = [dump(1, risk_score=0.9), dump(2, risk_score=0.4), dump(3, risk_score=0.7, area_sqm=300)]
    res = optimize_budget(dumps, budget)
    max_benefit = sum(max(o["benefit"] for o in _site_options(d)) for d in dumps)
    expected = 100 * brute_force(dumps, budget) / max_benefit
    assert res["risk_reduction_pct"] == pytest.approx(expected, abs=0.1)
    assert res["spent_inr"] <= budget


def test_budget_zero_spends_nothing():
    res = optimize_budget([dump(1)], 0)
    assert res["spent_inr"] == 0 and res["plan"] == [] and res["risk_reduction_pct"] == 0


def test_budget_one_intervention_per_site():
    res = optimize_budget([dump(i) for i in range(4)], 10_000_000)
    ids = [p["dump_id"] for p in res["plan"]]
    assert len(ids) == len(set(ids)) == 4
    assert res["risk_reduction_pct"] == pytest.approx(100.0)


def test_budget_curve_is_monotonic():
    res = optimize_budget([dump(i, risk_score=0.3 + i / 10) for i in range(5)], 200_000)
    ys = [p["risk_reduction_pct"] for p in res["curve"]]
    xs = [p["budget_inr"] for p in res["curve"]]
    assert xs == sorted(xs) and ys == sorted(ys)
    assert xs[0] == 0 and ys[-1] == pytest.approx(100.0)


def test_budget_negative_rejected():
    with pytest.raises(ValueError):
        optimize_budget([dump(1)], -1)


def test_budget_ignores_resolved_and_handles_no_sites():
    res = optimize_budget([dump(1, status="Resolved")], 100_000)
    assert res["sites_total"] == 0 and res["plan"] == [] and res["curve"] == []


def test_intervention_costs_are_step_multiples():
    for o in _site_options(dump(1)):
        assert o["cost_inr"] % BUDGET_STEP_INR == 0


# ── emerging hotspots ──────────────────────────────────────────────────────

def cell(cid, lat, lon, risk, **props):
    p = {"cell_id": cid, "risk_score": risk, "dist_road_m": 100, "dist_collection_m": 300,
         "hist_dump_density": 0, "night_light_idx": 0.1, "land_use": "Mixed"}
    p.update(props)
    return {"type": "Feature", "properties": p, "geometry": {"type": "Point", "coordinates": [lon, lat]}}


def test_hotspots_exclude_low_risk_and_cells_near_dumps():
    cells = [
        cell("NEAR", 13.0500, 77.62, 0.95),   # on top of a dump
        cell("FAR", 13.0600, 77.62, 0.95),    # ~1.1 km away
        cell("LOW", 13.0700, 77.62, 0.30),
    ]
    out = find_emerging_hotspots(cells, [dump(0, lat=13.05, lon=77.62)])
    assert [h["cell_id"] for h in out] == ["FAR"]
    assert out[0]["nearest_active_dump_m"] > 1000


def test_hotspots_drivers_are_explained():
    cells = [cell(f"C{i}", 13.0 + i * 0.01, 77.6, 0.2) for i in range(10)]
    cells.append(cell("HOT", 13.5, 77.6, 0.99, dist_road_m=5, dist_collection_m=900, night_light_idx=0.0))
    out = find_emerging_hotspots(cells, [])
    assert out[0]["cell_id"] == "HOT"
    feats = {d["feature"] for d in out[0]["drivers"]}
    assert {"dist_road_m", "dist_collection_m"} <= feats
    assert out[0]["nearest_active_dump_m"] is None


def test_hotspots_top_limit_and_sorting():
    cells = [cell(f"C{i}", 13.0 + i * 0.01, 77.6, 0.7 + i * 0.01) for i in range(20)]
    out = find_emerging_hotspots(cells, [], top=5)
    assert len(out) == 5
    scores = [h["risk_score"] for h in out]
    assert scores == sorted(scores, reverse=True)


def test_hotspots_empty_grid():
    assert find_emerging_hotspots([], [dump(1)]) == []


# ── briefing ───────────────────────────────────────────────────────────────

def test_briefing_with_and_without_p1():
    q = compute_priority_queue([dump(1, risk_score=1, recurrence_risk=1, water_risk="High",
                                     detected_date="2026-01-01")], {"D1": 3}, today=TODAY)
    b = build_briefing(q, [], [], [], {"ward_name": "X", "wascore": 90, "grade": "F"}, today=TODAY)
    assert b["p1_count"] == 1 and "24 h" in b["headline"]
    assert {i["kind"] for i in b["items"]} == {"dispatch", "accountability"}

    empty = build_briefing([], [], None, None, None, today=TODAY)
    assert empty["p1_count"] == 0 and empty["items"] == []
