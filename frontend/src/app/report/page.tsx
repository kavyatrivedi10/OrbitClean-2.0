"use client";

import Link from "next/link";
import { useState } from "react";
import type { Briefing, PriorityItem, ScenarioResult } from "@/types";
import { WARDS } from "@/lib/data";
import { useApi } from "@/lib/api";
import { TIER_STYLE, formatINR, slaLabel } from "@/lib/format";

interface Compliance {
  ward_id: number;
  ward_name: string;
  wascore: number;
  grade: string;
  swm_compliance: {
    collection_target_hrs: number;
    actual_frequency_hrs: number;
    compliant: boolean;
    last_inspection: string;
    active_violations: number;
    pct_resolved: number;
  };
  active_dumps: number;
  generated_at: string;
  swm_rule_ref: string;
}

export default function ReportPage() {
  const [wardId, setWardId] = useState(26);
  const compliance = useApi<Compliance>(`/api/compliance/${wardId}`);
  const priority = useApi<{ queue: PriorityItem[] }>("/api/priority");
  const briefing = useApi<Briefing>("/api/briefing");
  const scenario = useApi<ScenarioResult>("/api/scenario/optimize", { budget_inr: 150000 });

  const c = compliance.data;
  const offline = [compliance, priority, briefing, scenario].some((x) => x.error && /fetch|network|abort|timeout/i.test(x.error));

  return (
    <div className="h-full overflow-auto report-bg">
      {/* toolbar (hidden when printing) */}
      <div className="no-print sticky top-0 z-10 flex items-center gap-3 px-6 py-3 glass-bar">
        <Link href="/" className="text-[12px] font-medium text-[var(--primary)] hover:underline">← Dashboard</Link>
        <div className="flex-1" />
        <label className="text-[11px] text-[var(--tx2)]" htmlFor="ward">Ward</label>
        <select
          id="ward"
          value={wardId}
          onChange={(e) => setWardId(Number(e.target.value))}
          className="rounded-md border border-[var(--border)] bg-[var(--card)] px-2 py-1 text-[12px]"
        >
          {WARDS.map((w) => <option key={w.ward_id} value={w.ward_id}>{w.ward_name} ({w.ward_id})</option>)}
        </select>
        <button onClick={() => window.print()} className="btn-primary">Print / Save PDF</button>
      </div>

      <article className="report-sheet">
        <header className="flex items-start justify-between gap-6 pb-5 border-b border-[var(--border)]">
          <div>
            <div className="text-[11px] uppercase tracking-[0.14em] text-[var(--mu)]">SWM Rules 2026 · Digital audit trail</div>
            <h1 className="mt-1 text-[26px] font-extrabold leading-tight" style={{ fontFamily: "var(--font-syne), sans-serif" }}>
              Ward Compliance Report
            </h1>
            <div className="mt-1 text-[13px] text-[var(--tx2)]">
              {c ? `${c.ward_name} · Ward ${c.ward_id}` : "Loading…"} · Generated {c ? new Date(c.generated_at).toLocaleString("en-IN") : "—"}
            </div>
          </div>
          {c && (
            <div className="text-center rounded-xl px-5 py-3 border border-[var(--border)]">
              <div className="text-[10px] uppercase tracking-wide text-[var(--mu)]">WAScore</div>
              <div className="text-[28px] font-extrabold tabular-nums">{c.wascore}</div>
              <div className="text-[11px] font-semibold">Grade {c.grade}</div>
            </div>
          )}
        </header>

        {offline && (
          <div className="mt-4 info-box-amber text-[12px]">
            The backend API is offline. Start it with <code>.venv/bin/uvicorn backend.app:app --port 8000</code> and reload.
          </div>
        )}
        {compliance.error && !offline && <div className="mt-4 info-box-amber text-[12px]">{compliance.error}</div>}

        {c && (
          <section className="mt-6">
            <h2 className="report-h2">1 · Compliance status</h2>
            <div className="grid grid-cols-4 gap-3">
              <Metric label="Collection target" value={`${c.swm_compliance.collection_target_hrs} h`} />
              <Metric label="Actual frequency" value={`${c.swm_compliance.actual_frequency_hrs} h`} tone={c.swm_compliance.compliant ? "good" : "bad"} />
              <Metric label="Active violations" value={String(c.swm_compliance.active_violations)} tone={c.swm_compliance.active_violations ? "bad" : "good"} />
              <Metric label="Resolved this week" value={`${c.swm_compliance.pct_resolved}%`} />
            </div>
            <p className="mt-3 text-[12px] text-[var(--tx2)]">
              Status: <b style={{ color: c.swm_compliance.compliant ? "#15803d" : "#b91c1c" }}>
                {c.swm_compliance.compliant ? "Compliant" : "Non-compliant"}
              </b> with the 24-hour collection rule. Last inspection {c.swm_compliance.last_inspection}. {c.swm_rule_ref}.
            </p>
          </section>
        )}

        {briefing.data && (
          <section className="mt-6">
            <h2 className="report-h2">2 · Situation summary</h2>
            <p className="text-[13px] font-semibold">{briefing.data.headline}</p>
            <ul className="mt-2 list-disc pl-5 text-[12px] text-[var(--tx2)] flex flex-col gap-1">
              {briefing.data.items.map((i) => <li key={i.title}><b className="text-[var(--tx)]">{i.title}.</b> {i.detail}</li>)}
            </ul>
          </section>
        )}

        {priority.data && (
          <section className="mt-6">
            <h2 className="report-h2">3 · Action priority queue (Thanisandra pilot)</h2>
            <table className="report-table">
              <thead>
                <tr><th>#</th><th>Site</th><th>Tier</th><th>Score</th><th>SLA</th><th>Key reasons</th></tr>
              </thead>
              <tbody>
                {priority.data.queue.map((q) => (
                  <tr key={q.dump_id}>
                    <td>{q.rank}</td>
                    <td><b>{q.name}</b><div className="text-[10px] text-[var(--mu)]">{q.dump_id} · {q.lat.toFixed(5)}, {q.lon.toFixed(5)}</div></td>
                    <td><span className="font-bold" style={{ color: TIER_STYLE[q.tier].color }}>{q.tier}</span></td>
                    <td className="tabular-nums">{q.priority_score}</td>
                    <td>{slaLabel(q.sla_hours)}</td>
                    <td className="text-[11px]">{q.reasons.slice(0, 3).join("; ")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        )}

        {scenario.data && (
          <section className="mt-6">
            <h2 className="report-h2">4 · Recommended deterrence investment (₹1.5 L budget)</h2>
            <p className="text-[12px] text-[var(--tx2)] mb-2">
              Optimal plan cuts risk-weighted dumping by <b className="text-[var(--tx)]">{scenario.data.risk_reduction_pct}%</b>,
              preventing ~{scenario.data.incidents_prevented_per_year.toFixed(0)} incidents a year and saving{" "}
              {formatINR(scenario.data.annual_savings_inr)} a year in cleanup costs
              {scenario.data.payback_months ? ` (payback ≈ ${scenario.data.payback_months} months)` : ""}.
            </p>
            <table className="report-table">
              <thead><tr><th>Site</th><th>Intervention</th><th>Cost</th><th>Dumping cut</th><th>Savings / yr</th></tr></thead>
              <tbody>
                {scenario.data.plan.map((p) => (
                  <tr key={p.dump_id}>
                    <td>{p.name}</td>
                    <td>{p.intervention_name}</td>
                    <td className="tabular-nums">{formatINR(p.cost_inr, false)}</td>
                    <td>{p.dump_reduction_pct}%</td>
                    <td className="tabular-nums">{formatINR(p.annual_savings_inr)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        )}

        <footer className="mt-8 pt-4 border-t border-[var(--border)] text-[10px] text-[var(--mu)]">
          Evidence sources: Sentinel-2A L2A detections, XGBoost risk grid (552 cells), citizen photo reports, driver before/after GPS photos.
          Generated by OrbitClean 2.0.
        </footer>
      </article>
    </div>
  );
}

function Metric({ label, value, tone }: { label: string; value: string; tone?: "good" | "bad" }) {
  const color = tone === "good" ? "#15803d" : tone === "bad" ? "#b91c1c" : "var(--tx)";
  return (
    <div className="rounded-lg border border-[var(--border)] px-3 py-2.5">
      <div className="text-[10px] uppercase tracking-wide text-[var(--mu)]">{label}</div>
      <div className="text-[18px] font-bold tabular-nums" style={{ color }}>{value}</div>
    </div>
  );
}
