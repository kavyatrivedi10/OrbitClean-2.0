"use client";

import { useEffect, useState } from "react";
import { Area, AreaChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { ScenarioResult } from "@/types";
import { useApi } from "@/lib/api";
import { formatINR, interpolateCurve } from "@/lib/format";
import OfflineNotice from "@/components/OfflineNotice";

const MAX_BUDGET = 400_000;
const STEP = 5_000;

interface Props {
  onFocus: (lat: number, lon: number) => void;
}

export default function BudgetPlanner({ onFocus }: Props) {
  const [budget, setBudget] = useState(150_000);
  const [committed, setCommitted] = useState(budget);

  // Debounce the slider so dragging doesn't fire a request per pixel.
  useEffect(() => {
    const id = setTimeout(() => setCommitted(budget), 250);
    return () => clearTimeout(id);
  }, [budget]);

  const { data, error, loading, reload } = useApi<ScenarioResult>("/api/scenario/optimize", { budget_inr: committed });
  const [last, setLast] = useState<ScenarioResult | null>(null);
  if (data && data !== last) setLast(data);
  const r = data ?? last;
  const preview = r ? interpolateCurve(r.curve, budget) : 0;

  return (
    <div className="card">
      <div className="card-header">
        <div>
          <span className="card-title">Deterrence Budget Planner</span>
          <div className="text-[9.5px] text-[var(--mu)] mt-0.5">Exact optimiser · best intervention mix for your budget</div>
        </div>
        <span className="badge badge-purple">Knapsack DP</span>
      </div>

      <div className="p-3 flex flex-col gap-3">
        <div>
          <div className="flex items-baseline justify-between">
            <label htmlFor="budget" className="section-label">Budget</label>
            <span className="text-[18px] font-bold tabular-nums text-[var(--tx)]">{formatINR(budget, false)}</span>
          </div>
          <input
            id="budget"
            type="range"
            min={0}
            max={MAX_BUDGET}
            step={STEP}
            value={budget}
            onChange={(e) => setBudget(Number(e.target.value))}
            className="range w-full mt-1.5"
            style={{ ["--pct" as string]: `${(budget / MAX_BUDGET) * 100}%` }}
          />
          <div className="flex justify-between text-[9px] text-[var(--mu)] mt-0.5">
            <span>₹0</span><span>{formatINR(MAX_BUDGET / 2)}</span><span>{formatINR(MAX_BUDGET)}</span>
          </div>
        </div>

        {error && !r && <OfflineNotice error={error} onRetry={reload} />}

        {r && (
          <>
            <div className="grid grid-cols-3 gap-2">
              <Stat label="Risk cut" value={`${(loading ? preview : r.risk_reduction_pct).toFixed(0)}%`} color="#16a34a" />
              <Stat label="Incidents / yr" value={`−${r.incidents_prevented_per_year.toFixed(0)}`} color="#dc2626" />
              <Stat label="Payback" value={r.payback_months ? `${r.payback_months} mo` : "—"} color="#1d4ed8" />
              <Stat label="Savings / yr" value={formatINR(r.annual_savings_inr)} color="#059669" />
              <Stat label="CO₂ avoided" value={`${r.co2_avoided_tonnes_per_year} t`} color="#0891b2" />
              <Stat label="Sites" value={`${r.sites_covered}/${r.sites_total}`} color="#7c3aed" />
            </div>

            <div className="h-28 -mx-1">
              <ResponsiveContainer width="100%" height="100%" minWidth={0} initialDimension={{ width: 360, height: 112 }}>
                <AreaChart data={r.curve} margin={{ top: 6, right: 8, left: -18, bottom: 0 }}>
                  <defs>
                    <linearGradient id="impact" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#16a34a" stopOpacity={0.45} />
                      <stop offset="100%" stopColor="#16a34a" stopOpacity={0.02} />
                    </linearGradient>
                  </defs>
                  <XAxis dataKey="budget_inr" type="number" domain={[0, "dataMax"]} tickFormatter={(v) => formatINR(v)} tick={{ fontSize: 9, fill: "var(--mu)" }} axisLine={false} tickLine={false} />
                  <YAxis domain={[0, 100]} tickFormatter={(v) => `${v}%`} tick={{ fontSize: 9, fill: "var(--mu)" }} axisLine={false} tickLine={false} />
                  <Tooltip
                    formatter={(v) => [`${v}%`, "Risk reduction"]}
                    labelFormatter={(v) => formatINR(Number(v), false)}
                    contentStyle={{ fontSize: 11, borderRadius: 8, border: "1px solid var(--border)", background: "var(--card)" }}
                  />
                  <Area type="stepAfter" dataKey="risk_reduction_pct" stroke="#16a34a" strokeWidth={2} fill="url(#impact)" isAnimationActive={false} />
                  <ReferenceLine x={budget} stroke="#7c3aed" strokeDasharray="4 3" />
                </AreaChart>
              </ResponsiveContainer>
            </div>

            <div>
              <div className="section-label mb-1.5">Optimal plan</div>
              {r.plan.length === 0 ? (
                <div className="text-[11px] text-[var(--mu)]">Increase the budget to fund the first intervention (from ₹5,000).</div>
              ) : (
                <ul className="flex flex-col gap-1">
                  {r.plan.map((p) => (
                    <li key={p.dump_id}>
                      <button
                        onClick={() => onFocus(p.lat, p.lon)}
                        className="w-full flex items-center gap-2 rounded-md px-2 py-1.5 text-left bg-[var(--card-raised)] hover:brightness-95 border border-transparent hover:border-[var(--border)]"
                      >
                        <span className="w-5 h-5 rounded text-[10px] font-bold flex items-center justify-center text-white shrink-0" style={{ background: "#7c3aed" }}>{p.intervention_id}</span>
                        <div className="min-w-0 flex-1">
                          <div className="text-[11px] font-semibold truncate text-[var(--tx)]">{p.intervention_name}</div>
                          <div className="text-[9.5px] text-[var(--mu)] truncate">{p.name} · −{p.dump_reduction_pct}% dumping</div>
                        </div>
                        <span className="text-[11px] font-bold tabular-nums text-[var(--tx2)]">{formatINR(p.cost_inr)}</span>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
              <div className="mt-2 text-[9.5px] text-[var(--mu)]">
                Spent {formatINR(r.spent_inr, false)} of {formatINR(r.budget_inr, false)}. Benefit = incidents prevented × site risk.
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

function Stat({ label, value, color }: { label: string; value: string; color: string }) {
  return (
    <div className="kpi-pill">
      <span className="kpi-value" style={{ color }}>{value}</span>
      <span className="kpi-label">{label}</span>
    </div>
  );
}
