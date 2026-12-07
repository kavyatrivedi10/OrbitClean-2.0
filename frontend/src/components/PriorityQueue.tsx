"use client";

import { useState } from "react";
import type { PriorityItem } from "@/types";
import { useApi } from "@/lib/api";
import { FACTOR_COLORS, FACTOR_LABELS, TIER_STYLE, slaLabel } from "@/lib/format";
import OfflineNotice from "@/components/OfflineNotice";

interface Props {
  onFocus: (item: PriorityItem) => void;
}

export default function PriorityQueue({ onFocus }: Props) {
  const { data, error, loading, reload } = useApi<{ queue: PriorityItem[] }>("/api/priority", undefined, 20000);
  const [open, setOpen] = useState<string | null>(null);
  const queue = data?.queue ?? [];

  return (
    <div className="card">
      <div className="card-header">
        <div>
          <span className="card-title">Action Priority Queue</span>
          <div className="text-[9.5px] text-[var(--mu)] mt-0.5">Risk · water · recurrence · size · age · citizens → one score</div>
        </div>
        <div className="flex gap-1">
          {(["P1", "P2", "P3"] as const).map((t) => (
            <span key={t} className="badge" style={{ background: TIER_STYLE[t].bg, color: TIER_STYLE[t].color }}>
              {t} {queue.filter((q) => q.tier === t).length}
            </span>
          ))}
        </div>
      </div>

      {error && <OfflineNotice error={error} onRetry={reload} />}
      {loading && !error && <div className="p-3 flex flex-col gap-2">{[0, 1, 2].map((i) => <div key={i} className="skeleton h-14" />)}</div>}

      <ul className="divide-y divide-[var(--border)]">
        {queue.map((q) => {
          const tier = TIER_STYLE[q.tier];
          const expanded = open === q.dump_id;
          return (
            <li key={q.dump_id} className="fade-in">
              <button
                className="w-full text-left px-3 py-2.5 flex items-center gap-3 hover:bg-[var(--card-raised)] transition-colors"
                style={expanded ? { background: tier.bg, boxShadow: `inset 3px 0 0 ${tier.color}` } : undefined}
                onClick={() => { setOpen(expanded ? null : q.dump_id); onFocus(q); }}
                aria-expanded={expanded}
              >
                <ScoreRing score={q.priority_score} color={tier.color} />
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-1.5">
                    <span className="text-[10px] font-bold px-1.5 rounded" style={{ background: tier.bg, color: tier.color }}>{q.tier}</span>
                    <span className="text-[12px] font-semibold truncate text-[var(--tx)]">{q.name}</span>
                  </div>
                  <div className="text-[10px] text-[var(--tx2)] truncate mt-0.5">{q.reasons[0]}</div>
                  <StackedBar contributions={q.contributions} />
                </div>
                <div className="text-right shrink-0">
                  <div className="text-[9px] uppercase tracking-wide text-[var(--mu)]">SLA</div>
                  <div className="text-[11px] font-bold" style={{ color: tier.color }}>{slaLabel(q.sla_hours)}</div>
                </div>
              </button>
              {expanded && (
                <div className="px-3 pb-3 -mt-0.5 fade-in">
                  <div className="rounded-lg p-2.5 bg-[var(--card-raised)] border border-[var(--border)]">
                    <div className="section-label mb-1.5">Why this rank</div>
                    <ul className="flex flex-col gap-1 mb-2">
                      {q.reasons.map((r) => (
                        <li key={r} className="text-[10.5px] text-[var(--tx2)] flex gap-1.5"><span style={{ color: tier.color }}>●</span>{r}</li>
                      ))}
                    </ul>
                    <div className="grid grid-cols-3 gap-1.5">
                      {Object.entries(q.contributions).map(([k, v]) => (
                        <div key={k} className="rounded-md px-2 py-1 bg-[var(--card)] border border-[var(--border)]">
                          <div className="text-[8.5px] uppercase tracking-wide text-[var(--mu)]">{FACTOR_LABELS[k] ?? k}</div>
                          <div className="text-[11px] font-bold" style={{ color: FACTOR_COLORS[k] }}>+{v}</div>
                        </div>
                      ))}
                    </div>
                    {q.recommended_intervention && (
                      <div className="mt-2 text-[10.5px] text-[var(--tx2)]">
                        Recommended deterrent: <b className="text-[var(--tx)]">{q.recommended_intervention}</b>
                      </div>
                    )}
                  </div>
                </div>
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

function ScoreRing({ score, color }: { score: number; color: string }) {
  const r = 15, c = 2 * Math.PI * r;
  return (
    <div className="relative w-10 h-10 shrink-0">
      <svg viewBox="0 0 40 40" className="w-10 h-10 -rotate-90">
        <circle cx="20" cy="20" r={r} fill="none" stroke="var(--border)" strokeWidth="4" />
        <circle cx="20" cy="20" r={r} fill="none" stroke={color} strokeWidth="4" strokeLinecap="round"
          strokeDasharray={c} strokeDashoffset={c * (1 - score / 100)} style={{ transition: "stroke-dashoffset .6s ease" }} />
      </svg>
      <span className="absolute inset-0 flex items-center justify-center text-[11px] font-bold tabular-nums text-[var(--tx)]">
        {Math.round(score)}
      </span>
    </div>
  );
}

function StackedBar({ contributions }: { contributions: Record<string, number> }) {
  return (
    <div className="mt-1.5 flex h-1.5 w-full overflow-hidden rounded-full bg-[var(--border)]" title="Score breakdown">
      {Object.entries(contributions).map(([k, v]) => (
        <div key={k} style={{ width: `${v}%`, background: FACTOR_COLORS[k] }} />
      ))}
    </div>
  );
}
