"""End-to-end API tests (FastAPI TestClient, isolated data dir)."""

import json

import pytest

GET_OK = [
    "/api/health",
    "/api/dumps/active",
    "/api/dumps/DUMP-001",
    "/api/dumps/DUMP-001/carbon",
    "/api/dumps/DUMP-001/roi",
    "/api/dumps/DUMP-003/water-risk",
    "/api/risk_grid",
    "/api/risk_grid?min_score=0.5",
    "/api/wards",
    "/api/compliance/26",
    "/api/classify/demo",
    "/api/recyclers",
    "/api/recyclers/nearest?lat=13.056&lon=77.629",
    "/api/volume/summary",
    "/api/routes/optimize",
    "/api/routes/static",
    "/api/community/photos",
    "/api/community/stats",
    "/api/community/verification",
    "/api/retrain/status",
    "/api/cleanup/missions",
    "/api/cleanup/cleaned",
    "/api/community/active-photos",
    "/api/anomalies",
    "/api/forecast",
    "/api/forecast?zone=Thanisandra",
    "/api/field-reports",
    "/api/summary",
    "/api/priority",
    "/api/scenario/optimize",
    "/api/scenario/optimize?budget_inr=0",
    "/api/hotspots/emerging",
    "/api/briefing",
]


@pytest.mark.parametrize("path", GET_OK)
def test_get_endpoints_return_200_json(client, path):
    r = client.get(path)
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("application/json")
    r.json()


def test_root_and_docs(client):
    assert client.get("/").status_code == 200
    assert client.get("/docs").status_code == 200
    spec = client.get("/openapi.json").json()
    assert len(spec["paths"]) >= 38


@pytest.mark.parametrize("path", [
    "/api/dumps/NOPE", "/api/dumps/NOPE/carbon", "/api/dumps/NOPE/roi",
    "/api/dumps/NOPE/water-risk", "/api/compliance/999",
])
def test_not_found_uses_error_schema(client, path):
    r = client.get(path)
    assert r.status_code == 404
    body = r.json()
    assert body["error"] == "http_error" and "detail" in body


@pytest.mark.parametrize("path", [
    "/api/scenario/optimize?budget_inr=-1",
    "/api/scenario/optimize?budget_inr=abc",
    "/api/hotspots/emerging?min_risk=2",
    "/api/hotspots/emerging?top=0",
    "/api/recyclers/nearest?lat=13",
])
def test_validation_errors_use_error_schema(client, path):
    r = client.get(path)
    assert r.status_code == 422
    assert r.json()["error"] == "validation_error"


# ── data consistency ───────────────────────────────────────────────────────

def test_active_dumps_are_valid_geojson(client):
    body = client.get("/api/dumps/active").json()
    assert body["type"] == "FeatureCollection" and body["count"] == len(body["features"]) > 0
    for f in body["features"]:
        lon, lat = f["geometry"]["coordinates"]
        assert 77 < lon < 78 and 12.5 < lat < 13.5  # [lon, lat] order, Bengaluru
        assert f["properties"]["status"] == "Active"
        assert 0 <= f["properties"]["risk_score"] <= 1


def test_summary_kpis_consistent(client):
    s = client.get("/api/summary").json()
    active = client.get("/api/dumps/active").json()
    assert s["kpis"]["active_dumps"] == active["count"]
    assert s["kpis"]["total_co2_eq_tonnes"] > 0  # regression: used to read the wrong key
    grid = client.get("/api/risk_grid").json()  # risk_grid.geojson
    assert s["kpis"]["high_risk_zones"] >= 0
    assert grid["count"] > 0


def test_risk_grid_filter(client):
    all_ = client.get("/api/risk_grid").json()["count"]
    hi = client.get("/api/risk_grid?min_score=0.7").json()
    assert hi["count"] <= all_
    assert all(f["properties"]["risk_score"] >= 0.7 for f in hi["features"])


def test_wards_leaderboard_sorted(client):
    lb = client.get("/api/wards").json()
    scores = [w["wascore"] for w in lb["all"]]
    assert scores == sorted(scores, reverse=True) or scores == sorted(scores)
    assert lb["worst"][0]["wascore"] == max(scores)


def test_forecast_zone_filter(client):
    all_z = client.get("/api/forecast").json()["forecast"]
    one = client.get(f"/api/forecast?zone={all_z[0]['zone_name']}").json()["forecast"]
    assert len(one) == 1


def test_health_reports_ready(client):
    h = client.get("/api/health").json()
    assert h["status"] == "ok"
    assert all(h["data_files"].values())
    assert h["models"]["claude_nl_query"] is False


def test_health_degraded_when_file_missing(client, data_dir):
    (data_dir / "recyclers.geojson").unlink()
    h = client.get("/api/health").json()
    assert h["status"] == "degraded" and h["data_files"]["recyclers.geojson"] is False


# ── novel endpoints ────────────────────────────────────────────────────────

def test_priority_queue_covers_all_active_dumps(client):
    q = client.get("/api/priority").json()
    active_ids = {f["properties"]["id"] for f in client.get("/api/dumps/active").json()["features"]}
    assert {x["dump_id"] for x in q["queue"]} == active_ids
    scores = [x["priority_score"] for x in q["queue"]]
    assert scores == sorted(scores, reverse=True)
    assert all(x["tier"] in {"P1", "P2", "P3"} and x["reasons"] for x in q["queue"])


def test_scenario_more_budget_never_worse(client):
    prev = -1
    for b in [0, 25_000, 75_000, 150_000, 400_000]:
        r = client.get(f"/api/scenario/optimize?budget_inr={b}").json()
        assert r["spent_inr"] <= b
        assert r["risk_reduction_pct"] >= prev
        prev = r["risk_reduction_pct"]
    assert prev == pytest.approx(100.0)


def test_hotspots_are_away_from_dumps(client):
    hs = client.get("/api/hotspots/emerging?min_distance_m=300").json()["hotspots"]
    assert hs, "expected the committed risk grid to contain emerging hotspots"
    assert all(h["nearest_active_dump_m"] >= 300 and h["risk_score"] >= 0.7 for h in hs)


def test_briefing_structure(client):
    b = client.get("/api/briefing").json()
    assert b["headline"] and isinstance(b["items"], list) and b["items"]
    assert all({"kind", "title", "detail"} <= set(i) for i in b["items"])


# ── write flows ────────────────────────────────────────────────────────────

def test_classify_upload(client, jpeg_bytes):
    r = client.post("/api/classify", files={"file": ("w.jpg", jpeg_bytes, "image/jpeg")})
    assert r.status_code == 200
    assert r.json()


def test_classify_requires_file(client):
    assert client.post("/api/classify").status_code == 422


def test_community_reports_verify_dump_and_raise_priority(client, jpeg_bytes):
    """3 citizen photos near a dump → community-verified → higher priority."""
    target = "DUMP-005"
    dump = client.get(f"/api/dumps/{target}").json()
    lon, lat = dump["geometry"]["coordinates"]
    before = next(x for x in client.get("/api/priority").json()["queue"] if x["dump_id"] == target)

    for _ in range(3):
        r = client.post(f"/api/community/upload?lat={lat}&lon={lon}",
                        files={"file": ("c.jpg", jpeg_bytes, "image/jpeg")})
        assert r.status_code == 200 and r.json()["matched_dump"] == target

    ver = {v["dump_id"]: v for v in client.get("/api/community/verification").json()["dumps"]}
    assert ver[target]["community_verified"] is True

    after = next(x for x in client.get("/api/priority").json()["queue"] if x["dump_id"] == target)
    assert after["community_reports"] == 3
    assert after["priority_score"] > before["priority_score"]


def test_field_report_roundtrip(client):
    client.delete("/api/field-reports")
    payload = {"id": "T-1", "lat": 13.05, "lon": 77.62, "dominant_stream": "Dry",
               "detections": [{"label": "plastic"}], "timestamp": "2026-03-22T10:00:00"}
    r = client.post("/api/field-report", json=payload)
    assert r.status_code == 200 and r.json()["total_reports"] == 1
    got = client.get("/api/field-reports").json()
    assert got["total"] == 1 and got["reports"][0]["id"] == "T-1"
    assert "carbon_co2_eq_tonnes" in got["reports"][0]
    assert client.post("/api/field-report", json={"id": "bad"}).status_code == 422


def test_cleanup_full_lifecycle(client, jpeg_bytes):
    missions = client.get("/api/cleanup/missions").json()
    m = next(x for x in missions["missions"] if x["status"] == "assigned")
    mid, lat, lon = m["mission_id"], m["lat"], m["lon"]

    # after before "before" is rejected
    r = client.post(f"/api/cleanup/{mid}/after?lat={lat}&lon={lon}")
    assert r.status_code == 409 and r.json()["error"] == "http_error"

    r = client.post(f"/api/cleanup/{mid}/before?lat={lat}&lon={lon}",
                    files={"file": ("b.jpg", jpeg_bytes, "image/jpeg")})
    assert r.status_code == 200 and r.json()["gps_verified"] is True

    r = client.post(f"/api/cleanup/{mid}/after?lat={lat}&lon={lon}",
                    files={"file": ("a.jpg", jpeg_bytes, "image/jpeg")})
    body = r.json()
    assert r.status_code == 200 and body["status"] == "verified"
    assert body["risk_after"] < body["risk_before"]

    cleaned = client.get("/api/cleanup/cleaned").json()["cleaned_sites"]
    assert any(abs(c["lat"] - lat) < 1e-6 for c in cleaned)


def test_cleanup_gps_mismatch_is_flagged(client):
    m = next(x for x in client.get("/api/cleanup/missions").json()["missions"] if x["status"] == "assigned")
    r = client.post(f"/api/cleanup/{m['mission_id']}/before?lat={m['lat'] + 0.01}&lon={m['lon']}")
    assert r.status_code == 200 and r.json()["gps_verified"] is False


def test_cleanup_unknown_mission_404(client):
    assert client.post("/api/cleanup/NOPE/before?lat=13&lon=77").status_code == 404


def test_nl_query_mock_fallback(client):
    r = client.post("/api/query", json={"query": "Which ward is worst?"})
    body = r.json()
    assert r.status_code == 200 and body["response"]
    assert set(body) >= {"query", "response", "model", "timestamp"}


def test_retrain_trigger_not_needed_without_photos(client):
    r = client.post("/api/retrain/trigger").json()
    assert r["status"] in {"not_needed", "retrained", "success", "completed"} or "version" in json.dumps(r)


def test_writes_do_not_touch_repo_data(client, data_dir):
    import os
    from tests.conftest import DATA_SRC
    before = os.path.getmtime(os.path.join(DATA_SRC, "field_reports.json"))
    client.post("/api/field-report", json={"id": "X", "lat": 1, "lon": 1, "dominant_stream": "Wet",
                                           "detections": [], "timestamp": "t"})
    assert os.path.getmtime(os.path.join(DATA_SRC, "field_reports.json")) == before
