"use client";

import type { HealthStatus } from "@/types";
import { useApi } from "@/lib/api";

/** Header pill: is the FastAPI backend live, degraded, or offline? */
export default function BackendStatus() {
  const { data, error, loading } = useApi<HealthStatus>("/api/health", undefined, 10000);

  const state = loading && !data ? "checking" : error ? "offline" : data?.status === "ok" ? "live" : "degraded";
  const style = {
    live: { color: "#15803d", bg: "var(--success-soft)", dot: "#16a34a", text: "API live" },
    degraded: { color: "#b45309", bg: "var(--amber-soft)", dot: "#d97706", text: "API degraded" },
    offline: { color: "#b91c1c", bg: "rgba(220,38,38,0.08)", dot: "#dc2626", text: "API offline · seed data" },
    checking: { color: "var(--mu)", bg: "var(--card-raised)", dot: "var(--mu)", text: "Connecting…" },
  }[state];

  const title = data
    ? `v${data.version} · XGBoost ${data.models.xgboost ? "on" : "off"} · Claude ${data.models.claude_nl_query ? "on" : "mock"}`
    : error ?? "";

  return (
    <span
      className="flex items-center gap-1.5 px-2.5 py-1 rounded-md text-[9.5px] font-medium"
      style={{ background: style.bg, color: style.color }}
      title={title}
      data-testid="backend-status"
    >
      <span className={`w-1.5 h-1.5 rounded-full ${state === "live" ? "animate-pulse" : ""}`} style={{ background: style.dot }} />
      {style.text}
    </span>
  );
}
