import type { PriorityTier } from "@/types";

/** ₹ amounts in the Indian numbering system, compacted to K / L / Cr. */
export function formatINR(n: number | null | undefined, compact = true): string {
  if (n === null || n === undefined || Number.isNaN(n)) return "—";
  const sign = n < 0 ? "-" : "";
  const a = Math.abs(n);
  if (!compact) return `${sign}₹${Math.round(a).toLocaleString("en-IN")}`;
  if (a >= 1e7) return `${sign}₹${trim(a / 1e7)}Cr`;
  if (a >= 1e5) return `${sign}₹${trim(a / 1e5)}L`;
  if (a >= 1e3) return `${sign}₹${trim(a / 1e3)}K`;
  return `${sign}₹${Math.round(a)}`;
}

function trim(x: number): string {
  return x >= 100 ? x.toFixed(0) : x.toFixed(x >= 10 ? 1 : 2).replace(/\.?0+$/, "");
}

export const TIER_STYLE: Record<PriorityTier, { color: string; bg: string; label: string }> = {
  P1: { color: "#dc2626", bg: "rgba(220,38,38,0.10)", label: "Critical" },
  P2: { color: "#ea580c", bg: "rgba(234,88,12,0.10)", label: "High" },
  P3: { color: "#0891b2", bg: "rgba(8,145,178,0.10)", label: "Routine" },
};

export function slaLabel(hours: number): string {
  if (hours <= 0) return "now";
  if (hours < 48) return `${hours} h`;
  return `${Math.round(hours / 24)} days`;
}

export const FACTOR_LABELS: Record<string, string> = {
  risk: "Satellite risk",
  recurrence: "Recurrence",
  water: "Water threat",
  size: "Site size",
  age: "Age",
  community: "Citizen reports",
};

export const FACTOR_COLORS: Record<string, string> = {
  risk: "#dc2626",
  recurrence: "#ea580c",
  water: "#0891b2",
  size: "#7c3aed",
  age: "#64748b",
  community: "#16a34a",
};

/** Map a 0–1 risk score to the dashboard colour scale. */
export function riskColor(score: number): string {
  if (score >= 0.85) return "#dc2626";
  if (score >= 0.7) return "#ea580c";
  if (score >= 0.5) return "#ca8a04";
  return "#16a34a";
}

/** Linear interpolation of the budget→impact curve (for the slider readout). */
export function interpolateCurve(curve: { budget_inr: number; risk_reduction_pct: number }[], budget: number): number {
  if (!curve.length) return 0;
  const pts = [...curve].sort((a, b) => a.budget_inr - b.budget_inr);
  if (budget <= pts[0].budget_inr) return pts[0].risk_reduction_pct;
  for (let i = 1; i < pts.length; i++) {
    const a = pts[i - 1], b = pts[i];
    if (budget <= b.budget_inr) {
      const t = (budget - a.budget_inr) / (b.budget_inr - a.budget_inr || 1);
      return a.risk_reduction_pct + t * (b.risk_reduction_pct - a.risk_reduction_pct);
    }
  }
  return pts[pts.length - 1].risk_reduction_pct;
}
