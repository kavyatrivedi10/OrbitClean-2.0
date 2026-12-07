# OrbitClean 2.0 — Run & Demo Guide

This guide gets you from a fresh clone to a running dashboard, then walks through a
10-minute demo. For the full technical write-up, see [README.md](README.md).

---

## 1. Prerequisites

| Tool | Version | Check |
|------|---------|-------|
| Python | **3.12 recommended** (3.10+ works on older OSes) | `python3.12 --version` |
| Node.js | 20+ (tested on 24) | `node --version` |
| npm | 10+ | `npm --version` |

> **macOS 26+ note:** the scipy wheels built for Python 3.10 fail to load on recent
> macOS (`__DATA/__thread_bss … zero-fill section` error), which breaks scikit-learn
> and the risk predictor. Use Python 3.12 (`brew install python@3.12`).

No API keys are needed. The AI chat has a built-in mock fallback. Set
`ANTHROPIC_API_KEY` only if you want live Claude answers.

---

## 2. Setup (one time)

From the project root:

```bash
scripts/setup.sh
```

This creates `.venv/` (preferring Python 3.12), installs `requirements-core.txt`,
checks that scikit-learn and XGBoost import, and runs `npm install` in `frontend/`.

<details>
<summary>Manual setup (what the script does)</summary>

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements-core.txt
cd frontend && npm install
```

`requirements.txt` additionally lists the heavy satellite and deep-learning stack
(rasterio, GDAL, torch, ultralytics, prophet). You only need it to regenerate data from raw
Sentinel-2 imagery. The API and dashboard run on the core set.
</details>

---

## 3. Run

```bash
scripts/start.sh
```

| What | URL |
|------|-----|
| Dashboard | http://localhost:3000 |
| Compliance report | http://localhost:3000/report |
| Mobile field capture | http://localhost:3000/mobile |
| API docs (Swagger) | http://localhost:8000/docs |

`Ctrl+C` stops both servers. To run them in separate terminals instead:

```bash
.venv/bin/uvicorn backend.app:app --reload --port 8000     # terminal 1 (project root)
cd frontend && npm run dev                                 # terminal 2
```

**"Address already in use"?** Another server already holds the port. Find and stop it:

```bash
lsof -nP -iTCP:8000 -sTCP:LISTEN     # or :3000
kill <PID>
```

The header pill shows **API live** when the dashboard can reach the backend. It shows
**API offline · seed data** when it can't: the map and most tabs still work from
seed data, while the Command tab shows how to start the API.

---

## 4. Test

```bash
scripts/test_all.sh          # pytest + tsc + eslint + vitest + production build
SKIP_BUILD=1 scripts/test_all.sh   # skip the slower Next.js build
scripts/smoke_test.sh        # HTTP smoke test against the running stack (read-only)
```

| Suite | What it covers | Count |
|-------|---------------|-------|
| `tests/test_api.py` | Every GET endpoint returns JSON 200. Unknown IDs and bad input return the `{"error","detail"}` schema. Data consistency checks (GeoJSON order, KPI totals). Full write flows: community photo → verification → priority bump, cleanup before/after lifecycle with GPS checks, field reports, NL-query mock | 65 |
| `tests/test_insights.py` | Priority index maths and tiers. Knapsack optimiser checked against brute force at 7 budgets. Hotspot distance and explanation logic. Briefing | 28 |
| `tests/test_ml_modules.py` | Carbon, ROI, volume and water-risk properties. Committed-data integrity (48 real S2 detections, 552-cell grid, ground truth within 100 m) | 18 |
| `backend/test_ward_scorer.py` | WAScore formula and leaderboard | 7 |
| `frontend/src/lib/__tests__` | ₹ formatting, SLA labels, curve interpolation, API client error handling | 24 |

API tests run against a **temporary copy of `data/`**, so uploads and missions never
change the committed ML outputs.

To regenerate the ML outputs in demo mode:

```bash
./run_demo.sh
```

This runs all 9 ML components. It snapshots `data/` first and restores it afterwards. Previously it
silently overwrote the 48 real Sentinel-2 detections with 4 synthetic ones.

---

## 5. Demo script (about 10 minutes)

Before the demo, open the dashboard in a 1440 px-wide window or larger, and confirm the
header says **API live**.

### Act 1: See it (2 min)
1. **Overview tab.** The map is centred on Thanisandra (Ward 26). Red/orange circles are
   satellite-detected dumps, the heat blobs are the XGBoost risk grid (552 cells,
   100 m), and dashed rectangles are collection zones.
2. Click **Market Area Dump (Hebbal)** in the list. The map flies to it, and the popup shows area,
   estimated weight, detection date and water risk.
3. Point at the header KPIs and the **Ward Accountability** leaderboard (Kodigehalli is
   grade F).

### Act 2: Decide (4 min). *New in this version*
4. Open the **Command** tab.
5. **Daily Ops Brief.** An auto-generated summary of the day's situation: how many P1 sites, the top
   site to clear, emerging hotspots, the surge anomaly and the worst ward.
6. **Action Priority Queue.** Each active dump gets a 0–100 *Action Priority Index* that
   fuses satellite risk, recurrence, water threat, size, age and citizen reports.
   The coloured bar shows how much each factor contributes. Click the top row to
   expand **Why this rank** (plain-language reasons and per-factor points), and
   the map flies to the site. Tiers map to SLAs: P1 = 24 h, P2 = 72 h, P3 = 7 days.
7. **Deterrence Budget Planner.** Drag the budget slider from ₹0 to ₹4 L:
   - The optimiser solves an exact *multiple-choice knapsack*: at most one intervention
     per site, maximising incidents prevented × site risk within the budget.
   - Watch the step curve (diminishing returns), the risk cut, payback months and
     CO₂ avoided update live.
   - Talking point: at **₹40K** it buys one motion light plus three signage kits and cuts
     22% of risk. At **₹1.5 L** it covers all 5 sites for a ~65% cut with a ~1.3-month payback.
   - Click a plan row to fly to that site.
8. **Emerging Hotspots.** These are high-risk cells with **no dump yet** (≥200 m from any active
   dump), each with the features that drive its risk ("Close to a road",
   "Poorly lit at night", "Far from a collection point"). Purple pulsing pins on the map
   (toggle **Predicted Hotspots**). Talking point: *act before dumping starts.*

### Act 3: Prove it (2 min)
9. Click **Report** in the header. This opens a printable **Ward Compliance Report**
   (SWM Rules 2026 digital audit trail): compliance status, situation summary, the
   ranked queue with GPS and reasons, and the recommended ₹1.5 L investment. Switch the ward
   in the dropdown, then **Print / Save PDF**.

### Act 4: Close the loop (2 min)
10. **Cleanup tab.** Generate missions, then upload a BEFORE and an AFTER photo for a mission.
    GPS is checked against a 150 m tolerance, and a verified cleanup turns the site green on the map
    with reduced risk.
11. **AI Chat tab.** Ask *"Which ward is performing worst?"* (mock answers unless
    `ANTHROPIC_API_KEY` is set).
12. Optional: open `/mobile` on a phone on the same Wi-Fi to submit a field capture. It
    appears live on the dashboard map within ~4 s.

### Reset between demos

```bash
curl -X DELETE http://localhost:8000/api/field-reports      # clear field captures
git checkout -- data/ && git clean -fd data/                 # restore committed data files
```

---

## 6. What's new in this version

| Area | Change |
|------|--------|
| **Novel: Action Priority Index** | `GET /api/priority`. Multi-factor, explainable dispatch queue with SLA tiers. Citizen reports raise priority as they arrive. |
| **Novel: Budget optimiser** | `GET /api/scenario/optimize?budget_inr=`. Exact knapsack DP over 5 interventions × all sites, plus a budget→impact curve. |
| **Novel: Emerging hotspots** | `GET /api/hotspots/emerging`. Predicts the next dump sites from the risk grid, with z-score feature explanations. |
| **Novel: Daily ops brief** | `GET /api/briefing`. A one-screen morning summary. |
| **Novel: Compliance report** | `/report`. Printable, audit-ready, per ward. |
| **Health** | `GET /api/health` drives the API live/degraded/offline pill. |
| **Fixes** | Missing `python-multipart` (backend crashed on start). Summary CO₂ always 0 (wrong key). Cleanup errors returned 200 (now 404/409). Consistent `{"error","detail"}` errors. `run_demo.sh` overwrote real data and called a missing script. Dark-mode hydration error. CSS reset silently disabled every Tailwind margin/padding. Map tiles required an API key (switched to OpenStreetMap). |
| **UI** | Command tab, pill navigation, gradient brand, glass map overlays that work in dark mode, skeleton loaders, animated hotspot pins, responsive header. |
| **Tests** | From 1 broken test to 118 backend + 24 frontend tests, plus a smoke-test script. |
