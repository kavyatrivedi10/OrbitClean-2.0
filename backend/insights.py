"""
OrbitClean 2.0 — Decision-intelligence layer.

Pure functions (no I/O) that turn the ML outputs into decisions:

* ``compute_priority_queue``  — Action Priority Index: fuses risk, recurrence,
  water contamination, site size, age and community evidence into one ranked
  dispatch queue with SLA tiers and human-readable reasons.
* ``optimize_budget``         — exact multiple-choice knapsack that picks at most
  one deterrence intervention per dump to maximise risk-weighted incidents
  prevented for a given budget, plus a budget-vs-impact curve.
* ``find_emerging_hotspots``  — high-risk grid cells with no active dump nearby
  ("where the next dump will appear"), with explainable feature drivers.
* ``build_briefing``          — a templated daily operations brief.

Everything here is deterministic so it can be unit-tested without a server.
"""

from __future__ import annotations

import math
from datetime import date, datetime
from typing import Any, Iterable

from ml.deterrence_roi import (
    CLEANUP_COST_INR,
    INTERVENTIONS,
    REOCCURRENCE_WEEKS,
    WEEKS_PER_YEAR,
    classify_site_size,
)

# ── Shared helpers ──────────────────────────────────────────────────────────

WATER_RISK_WEIGHT = {"Low": 0.2, "Medium": 0.6, "High": 1.0}

PRIORITY_WEIGHTS = {
    "risk": 0.30,
    "recurrence": 0.15,
    "water": 0.20,
    "size": 0.15,
    "age": 0.10,
    "community": 0.10,
}

TIERS = [
    # (min_score, tier, sla_hours, label)
    (70.0, "P1", 24, "Dispatch within 24 h"),
    (45.0, "P2", 72, "Dispatch within 72 h"),
    (0.0, "P3", 168, "Schedule this week"),
]

BUDGET_STEP_INR = 5_000  # every intervention cost is a multiple of this


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6_371_000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def flatten_dumps(features: Iterable[dict]) -> list[dict]:
    """GeoJSON features → flat dicts with lat/lon (GeoJSON is [lon, lat])."""
    out = []
    for f in features:
        lon, lat = f["geometry"]["coordinates"][:2]
        out.append({**f["properties"], "lat": lat, "lon": lon})
    return out


def _days_since(iso_date: str | None, today: date) -> int:
    if not iso_date:
        return 0
    try:
        d = datetime.fromisoformat(str(iso_date)[:10]).date()
    except ValueError:
        return 0
    return max(0, (today - d).days)


# ── 1. Action Priority Index ────────────────────────────────────────────────

def compute_priority_queue(
    dumps: list[dict],
    community_reports: dict[str, int] | None = None,
    today: date | None = None,
) -> list[dict]:
    """Rank active dumps by a 0–100 Action Priority Index.

    ``dumps`` are flat dump dicts (see :func:`flatten_dumps`).
    ``community_reports`` maps dump id → independent citizen reports.
    """
    today = today or date.today()
    community_reports = community_reports or {}
    active = [d for d in dumps if d.get("status", "Active") == "Active"]
    if not active:
        return []

    max_area = max(float(d.get("area_sqm") or 0) for d in active) or 1.0

    queue = []
    for d in active:
        age_days = _days_since(d.get("detected_date"), today)
        reports = int(community_reports.get(d.get("id"), d.get("community_reports") or 0))
        factors = {
            "risk": float(d.get("risk_score") or 0),
            "recurrence": float(d.get("recurrence_risk") or 0),
            "water": WATER_RISK_WEIGHT.get(d.get("water_risk", "Low"), 0.2),
            "size": min(1.0, float(d.get("area_sqm") or 0) / max_area),
            "age": min(1.0, age_days / 30.0),
            # 3 independent reports = community-verified (see ml/community_validator.py)
            "community": min(1.0, reports / 3.0),
        }
        contributions = {k: PRIORITY_WEIGHTS[k] * v * 100 for k, v in factors.items()}
        score = round(sum(contributions.values()), 1)
        tier, sla, label = next((t, s, l) for m, t, s, l in TIERS if score >= m)

        queue.append({
            "dump_id": d.get("id"),
            "name": d.get("name", d.get("id")),
            "lat": d["lat"],
            "lon": d["lon"],
            "swm_stream": d.get("swm_stream"),
            "priority_score": score,
            "tier": tier,
            "sla_hours": sla,
            "action": label,
            "recommended_intervention": d.get("best_intervention"),
            "age_days": age_days,
            "community_reports": reports,
            "factors": {k: round(v, 3) for k, v in factors.items()},
            "contributions": {k: round(v, 1) for k, v in contributions.items()},
            "reasons": _priority_reasons(d, factors, age_days, reports),
        })

    queue.sort(key=lambda q: (-q["priority_score"], q["dump_id"] or ""))
    for i, q in enumerate(queue, start=1):
        q["rank"] = i
    return queue


def _priority_reasons(d: dict, f: dict, age_days: int, reports: int) -> list[str]:
    reasons = []
    if f["risk"] >= 0.85:
        reasons.append(f"Critical satellite risk score ({f['risk']:.2f})")
    elif f["risk"] >= 0.7:
        reasons.append(f"High satellite risk score ({f['risk']:.2f})")
    # Ground-truth from citizens is strong evidence — keep it near the top.
    if reports >= 3:
        reasons.append(f"Community-verified ({reports} citizen reports)")
    elif reports > 0:
        reasons.append(f"{reports} citizen report(s)")
    if d.get("water_risk") == "High":
        reasons.append("Threatens a nearby water body")
    elif d.get("water_risk") == "Medium":
        reasons.append("Moderate water contamination risk")
    if f["recurrence"] >= 0.7:
        reasons.append(f"Likely to recur ({f['recurrence']:.0%} recurrence risk)")
    if f["size"] >= 0.75:
        reasons.append(f"Large footprint ({d.get('area_sqm')} m²)")
    if age_days >= 14:
        reasons.append(f"Unresolved for {age_days} days")
    if not d.get("cctv_coverage", False):
        reasons.append("No CCTV coverage")
    return reasons[:4] or ["Routine follow-up"]


# ── 2. Budget optimiser (multiple-choice knapsack) ──────────────────────────

def _site_options(d: dict) -> list[dict]:
    """Every intervention for one dump with its risk-weighted benefit."""
    site_size = classify_site_size(float(d.get("area_sqm") or 100))
    cleanup_cost = CLEANUP_COST_INR[site_size]
    risk = float(d.get("risk_score") or 0.5)
    baseline = WEEKS_PER_YEAR / REOCCURRENCE_WEEKS  # incidents / year
    co2 = float(d.get("carbon_co2_eq_tonnes") or 0)
    options = []
    for intv in INTERVENTIONS:
        frac = intv["dump_reduction_pct"] / 100.0
        prevented = baseline * frac
        options.append({
            "intervention_id": intv["id"],
            "intervention_name": intv["name"],
            "cost_inr": intv["cost_inr"],
            "dump_reduction_pct": intv["dump_reduction_pct"],
            "incidents_prevented_per_year": round(prevented, 2),
            "annual_savings_inr": round(prevented * cleanup_cost),
            "co2_avoided_tonnes_per_year": round(co2 * frac, 3),
            # objective: incidents prevented, weighted by how risky the site is
            "benefit": prevented * risk,
        })
    return options


def _knapsack(sites: list[tuple[dict, list[dict]]], capacity_units: int) -> tuple[float, list[int]]:
    """Exact DP: pick ≤1 option per site, total cost ≤ capacity. Returns (value, choice idx per site; -1 = none)."""
    n = len(sites)
    best = [[0.0] * (capacity_units + 1) for _ in range(n + 1)]
    pick = [[-1] * (capacity_units + 1) for _ in range(n + 1)]
    for i, (_, options) in enumerate(sites, start=1):
        for c in range(capacity_units + 1):
            best[i][c] = best[i - 1][c]
            for j, opt in enumerate(options):
                w = opt["cost_inr"] // BUDGET_STEP_INR
                if w <= c:
                    v = best[i - 1][c - w] + opt["benefit"]
                    if v > best[i][c] + 1e-9:
                        best[i][c], pick[i][c] = v, j
    choices, c = [-1] * n, capacity_units
    for i in range(n, 0, -1):
        j = pick[i][c]
        choices[i - 1] = j
        if j >= 0:
            c -= sites[i - 1][1][j]["cost_inr"] // BUDGET_STEP_INR
    return best[n][capacity_units], choices


def optimize_budget(dumps: list[dict], budget_inr: float, curve_points: int = 12) -> dict:
    """Optimal deterrence spend across active dumps for ``budget_inr``."""
    if budget_inr < 0:
        raise ValueError("budget_inr must be non-negative")
    active = [d for d in dumps if d.get("status", "Active") == "Active"]
    sites = [(d, _site_options(d)) for d in active]
    units = int(budget_inr // BUDGET_STEP_INR)

    max_benefit = sum(max(o["benefit"] for o in opts) for _, opts in sites) or 1.0
    max_useful_cost = sum(max(o["cost_inr"] for o in opts) for _, opts in sites)
    units = min(units, max_useful_cost // BUDGET_STEP_INR)

    value, choices = _knapsack(sites, units)

    plan, totals = [], {"cost": 0, "prevented": 0.0, "savings": 0, "co2": 0.0}
    for (d, opts), j in zip(sites, choices):
        if j < 0:
            continue
        o = opts[j]
        plan.append({
            "dump_id": d.get("id"),
            "name": d.get("name", d.get("id")),
            "lat": d["lat"],
            "lon": d["lon"],
            "risk_score": d.get("risk_score"),
            **{k: v for k, v in o.items() if k != "benefit"},
        })
        totals["cost"] += o["cost_inr"]
        totals["prevented"] += o["incidents_prevented_per_year"]
        totals["savings"] += o["annual_savings_inr"]
        totals["co2"] += o["co2_avoided_tonnes_per_year"]
    plan.sort(key=lambda p: -(p["risk_score"] or 0))

    # Budget → impact curve (each point solved exactly)
    curve = []
    if max_useful_cost > 0 and curve_points > 1:
        step = max(1, (max_useful_cost // BUDGET_STEP_INR) // (curve_points - 1))
        for u in list(range(0, max_useful_cost // BUDGET_STEP_INR + 1, step)) + [max_useful_cost // BUDGET_STEP_INR]:
            v, _ = _knapsack(sites, u)
            curve.append({"budget_inr": u * BUDGET_STEP_INR,
                          "risk_reduction_pct": round(100 * v / max_benefit, 1)})
        # de-duplicate the final point if the step landed on it already
        curve = list({p["budget_inr"]: p for p in curve}.values())

    return {
        "budget_inr": budget_inr,
        "spent_inr": totals["cost"],
        "unspent_inr": budget_inr - totals["cost"],
        "sites_covered": len(plan),
        "sites_total": len(active),
        "risk_reduction_pct": round(100 * value / max_benefit, 1),
        "incidents_prevented_per_year": round(totals["prevented"], 1),
        "annual_savings_inr": totals["savings"],
        "payback_months": round(12 * totals["cost"] / totals["savings"], 1) if totals["savings"] else None,
        "co2_avoided_tonnes_per_year": round(totals["co2"], 2),
        "plan": plan,
        "curve": curve,
        "method": "exact multiple-choice knapsack (dynamic programming, ₹5,000 resolution)",
    }


# ── 3. Emerging hotspots (explainable) ──────────────────────────────────────

# direction: +1 → higher value means higher risk, -1 → lower value means higher risk
DRIVER_FEATURES = {
    "dist_road_m": (-1, "Close to a road (easy vehicle access)"),
    "dist_collection_m": (+1, "Far from a collection point"),
    "hist_dump_density": (+1, "History of dumping nearby"),
    "night_light_idx": (-1, "Poorly lit at night"),
}


def find_emerging_hotspots(
    risk_cells: list[dict],
    active_dumps: list[dict],
    min_risk: float = 0.7,
    min_distance_m: float = 200.0,
    top: int = 10,
) -> list[dict]:
    """High-risk cells with no active dump within ``min_distance_m``."""
    if not risk_cells:
        return []

    stats = {}
    for feat in DRIVER_FEATURES:
        vals = [float(c["properties"].get(feat, 0) or 0) for c in risk_cells]
        mean = sum(vals) / len(vals)
        sd = math.sqrt(sum((v - mean) ** 2 for v in vals) / len(vals)) or 1.0
        stats[feat] = (mean, sd)

    out = []
    for cell in risk_cells:
        p = cell["properties"]
        score = float(p.get("risk_score", 0) or 0)
        if score < min_risk:
            continue
        lon, lat = cell["geometry"]["coordinates"][:2]
        nearest = min((haversine_m(lat, lon, d["lat"], d["lon"]) for d in active_dumps), default=float("inf"))
        if nearest < min_distance_m:
            continue

        drivers = []
        for feat, (direction, text) in DRIVER_FEATURES.items():
            if feat not in p:
                continue
            mean, sd = stats[feat]
            z = direction * (float(p[feat] or 0) - mean) / sd
            if z > 0.25:
                drivers.append({"feature": feat, "value": p[feat], "z": round(z, 2), "explanation": text})
        drivers.sort(key=lambda x: -x["z"])

        out.append({
            "cell_id": p.get("cell_id"),
            "lat": lat,
            "lon": lon,
            "risk_score": round(score, 3),
            "land_use": p.get("land_use"),
            "nearest_active_dump_m": None if math.isinf(nearest) else round(nearest),
            "drivers": drivers[:3],
            "recommended_action": "Pre-emptive signage + motion light" if score < 0.9
                                  else "Install community bin before dumping starts",
        })

    out.sort(key=lambda h: (-h["risk_score"], -(h["nearest_active_dump_m"] or 0)))
    return out[:top]


# ── 4. Daily operations briefing ────────────────────────────────────────────

def build_briefing(
    priority: list[dict],
    hotspots: list[dict],
    forecast: list[dict] | None,
    anomalies: list[dict] | None,
    worst_ward: dict | None,
    today: date | None = None,
) -> dict:
    today = today or date.today()
    p1 = [q for q in priority if q["tier"] == "P1"]
    headline = (
        f"{len(p1)} site(s) need dispatch within 24 h" if p1
        else "No P1 sites today — focus on prevention"
    )
    items: list[dict[str, Any]] = []
    if priority:
        top = priority[0]
        items.append({
            "kind": "dispatch",
            "title": f"Clear {top['name']} first",
            "detail": f"Priority {top['priority_score']}/100 — " + "; ".join(top["reasons"][:2]),
        })
    if hotspots:
        h = hotspots[0]
        why = h["drivers"][0]["explanation"].lower() if h["drivers"] else "high model risk"
        items.append({
            "kind": "prevent",
            "title": f"{len(hotspots)} emerging hotspot(s) with no dump yet",
            "detail": f"Top cell {h['cell_id']} at risk {h['risk_score']:.2f} — {why}.",
        })
    surge = [p for z in (forecast or []) for p in z.get("forecast", []) if p.get("surge")]
    if surge:
        items.append({
            "kind": "forecast",
            "title": f"{len(surge)} surge day(s) in the 7-day forecast",
            "detail": "Pre-position extra tippers on surge days.",
        })
    if anomalies:
        a = anomalies[0]
        items.append({
            "kind": "anomaly",
            "title": "Dumping surge anomaly detected",
            "detail": str(a.get("alert_message") or a.get("message") or a.get("zone_name") or "See Alerts tab"),
        })
    if worst_ward:
        items.append({
            "kind": "accountability",
            "title": f"{worst_ward.get('ward_name')} is the worst-performing ward",
            "detail": f"WAScore {worst_ward.get('wascore')} (grade {worst_ward.get('grade')}).",
        })
    return {
        "date": today.isoformat(),
        "headline": headline,
        "p1_count": len(p1),
        "items": items,
    }
