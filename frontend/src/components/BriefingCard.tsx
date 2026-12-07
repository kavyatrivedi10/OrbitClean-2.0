"use client";

import type { Briefing, BriefingItem } from "@/types";
import { useApi } from "@/lib/api";
import OfflineNotice from "@/components/OfflineNotice";

const KIND: Record<BriefingItem["kind"], { color: string; icon: string }> = {
  dispatch: { color: "#dc2626", icon: "M1 3h15v13H1zM16 8h4l3 3v5h-7z" },
  prevent: { color: "#7c3aed", icon: "M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" },
  forecast: { color: "#d97706", icon: "M3 3v18h18M7 14l4-4 4 4 5-6" },
  anomaly: { color: "#ea580c", icon: "M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0zM12 9v4M12 17h.01" },
  accountability: { color: "#0891b2", icon: "M3 21h18M5 21V7l7-4 7 4v14M9 21v-6h6v6" },
};

export default function BriefingCard() {
  const { data, error, loading, reload } = useApi<Briefing>("/api/briefing");

  return (
    <div className="card overflow-hidden">
      <div className="relative px-4 py-3.5 text-white" style={{ background: "linear-gradient(120deg,#1d4ed8 0%,#0891b2 60%,#059669 100%)" }}>
        <div className="absolute inset-0 opacity-20" style={{ backgroundImage: "radial-gradient(circle at 85% 20%, white 0, transparent 40%)" }} />
        <div className="relative flex items-center justify-between">
          <span className="text-[9.5px] font-semibold uppercase tracking-[0.12em] opacity-85">Daily Ops Brief</span>
          <span className="text-[10px] opacity-80">{data?.date ?? "…"}</span>
        </div>
        <div className="relative mt-1 text-[15px] font-bold leading-snug" style={{ fontFamily: "var(--font-syne), sans-serif" }}>
          {loading ? "Compiling today's brief…" : error ? "Brief unavailable" : data?.headline}
        </div>
      </div>

      {error && <OfflineNotice error={error} onRetry={reload} />}
      {loading && !error && (
        <div className="p-3 flex flex-col gap-2">
          {[0, 1, 2].map((i) => <div key={i} className="skeleton h-9" />)}
        </div>
      )}
      {data && (
        <ol className="p-2.5 flex flex-col gap-1.5">
          {data.items.map((item, i) => {
            const k = KIND[item.kind] ?? KIND.dispatch;
            return (
              <li key={i} className="flex gap-2.5 rounded-lg px-2.5 py-2 fade-in" style={{ background: "var(--card-raised)", animationDelay: `${i * 60}ms` }}>
                <span className="mt-0.5 w-6 h-6 shrink-0 rounded-md flex items-center justify-center" style={{ background: `${k.color}18`, color: k.color }}>
                  <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><path d={k.icon} /></svg>
                </span>
                <div className="min-w-0">
                  <div className="text-[11.5px] font-semibold text-[var(--tx)]">{item.title}</div>
                  <div className="text-[10.5px] leading-snug text-[var(--tx2)]">{item.detail}</div>
                </div>
              </li>
            );
          })}
        </ol>
      )}
    </div>
  );
}
