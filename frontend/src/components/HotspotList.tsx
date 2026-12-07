"use client";

import type { Hotspot } from "@/types";
import OfflineNotice from "@/components/OfflineNotice";

interface Props {
  hotspots: Hotspot[] | null;
  error: string | null;
  loading: boolean;
  onRetry: () => void;
  onFocus: (h: Hotspot) => void;
  showOnMap: boolean;
  onToggleMap: () => void;
}

export default function HotspotList({ hotspots, error, loading, onRetry, onFocus, showOnMap, onToggleMap }: Props) {
  return (
    <div className="card">
      <div className="card-header">
        <div>
          <span className="card-title">Emerging Hotspots</span>
          <div className="text-[9.5px] text-[var(--mu)] mt-0.5">High-risk cells with no dump yet. Act before dumping starts.</div>
        </div>
        <button
          onClick={onToggleMap}
          className="badge"
          style={showOnMap
            ? { background: "#7c3aed", color: "white" }
            : { background: "var(--purple-soft)", color: "#7c3aed", borderColor: "rgba(124,58,237,0.25)" }}
        >
          {showOnMap ? "On map" : "Show on map"}
        </button>
      </div>

      {error && <OfflineNotice error={error} onRetry={onRetry} />}
      {loading && !error && <div className="p-3 flex flex-col gap-2">{[0, 1].map((i) => <div key={i} className="skeleton h-12" />)}</div>}
      {hotspots && hotspots.length === 0 && (
        <div className="p-3 text-[11px] text-[var(--mu)]">No emerging hotspots. Every high-risk cell already has a tracked dump.</div>
      )}

      <ul className="p-2 flex flex-col gap-1.5">
        {(hotspots ?? []).map((h, i) => (
          <li key={h.cell_id} className="fade-in" style={{ animationDelay: `${i * 40}ms` }}>
            <button
              onClick={() => onFocus(h)}
              className="w-full text-left rounded-lg px-2.5 py-2 bg-[var(--card-raised)] border border-transparent hover:border-[rgba(124,58,237,0.35)] transition-colors"
            >
              <div className="flex items-center gap-2">
                <span className="relative flex w-2.5 h-2.5">
                  <span className="absolute inline-flex h-full w-full rounded-full bg-[#7c3aed] opacity-60 animate-ping" />
                  <span className="relative inline-flex w-2.5 h-2.5 rounded-full bg-[#7c3aed]" />
                </span>
                <span className="text-[11.5px] font-semibold text-[var(--tx)]">Cell {h.cell_id}</span>
                <span className="text-[10px] text-[var(--mu)]">{h.land_use ?? "—"}</span>
                <span className="ml-auto text-[11px] font-bold text-[#7c3aed] tabular-nums">{Math.round(h.risk_score * 100)}%</span>
              </div>
              <div className="mt-1 flex flex-wrap gap-1">
                {h.drivers.map((d) => (
                  <span key={d.feature} className="text-[9.5px] rounded px-1.5 py-0.5 bg-[var(--card)] border border-[var(--border)] text-[var(--tx2)]">
                    {d.explanation}
                  </span>
                ))}
              </div>
              <div className="mt-1 text-[9.5px] text-[var(--mu)]">
                {h.nearest_active_dump_m !== null ? `${h.nearest_active_dump_m} m from nearest dump · ` : ""}
                {h.recommended_action}
              </div>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
