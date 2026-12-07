import { describe, expect, it } from "vitest";
import { formatINR, interpolateCurve, riskColor, slaLabel, TIER_STYLE, FACTOR_COLORS, FACTOR_LABELS } from "@/lib/format";

describe("formatINR", () => {
  it.each([
    [0, "₹0"],
    [999, "₹999"],
    [5_000, "₹5K"],
    [25_000, "₹25K"],
    [150_000, "₹1.5L"],
    [1_317_086, "₹13.2L"],
    [25_000_000, "₹2.5Cr"],
    [-40_000, "-₹40K"],
  ])("compacts %d → %s", (n, s) => expect(formatINR(n)).toBe(s));

  it("uses Indian grouping when not compact", () => {
    expect(formatINR(150000, false)).toBe("₹1,50,000");
  });

  it("handles missing values", () => {
    expect(formatINR(null)).toBe("—");
    expect(formatINR(undefined)).toBe("—");
    expect(formatINR(Number.NaN)).toBe("—");
  });
});

describe("slaLabel", () => {
  it.each([[0, "now"], [24, "24 h"], [72, "3 days"], [168, "7 days"]])("%d h → %s", (h, s) =>
    expect(slaLabel(h)).toBe(s));
});

describe("riskColor", () => {
  it("follows the dashboard risk scale", () => {
    expect(riskColor(0.9)).toBe("#dc2626");
    expect(riskColor(0.85)).toBe("#dc2626");
    expect(riskColor(0.75)).toBe("#ea580c");
    expect(riskColor(0.6)).toBe("#ca8a04");
    expect(riskColor(0.2)).toBe("#16a34a");
  });
});

describe("interpolateCurve", () => {
  const curve = [
    { budget_inr: 0, risk_reduction_pct: 0 },
    { budget_inr: 100, risk_reduction_pct: 50 },
    { budget_inr: 200, risk_reduction_pct: 100 },
  ];
  it("interpolates between points", () => expect(interpolateCurve(curve, 50)).toBe(25));
  it("clamps below and above", () => {
    expect(interpolateCurve(curve, -10)).toBe(0);
    expect(interpolateCurve(curve, 999)).toBe(100);
  });
  it("accepts unsorted input and empty curves", () => {
    expect(interpolateCurve([...curve].reverse(), 150)).toBe(75);
    expect(interpolateCurve([], 10)).toBe(0);
  });
});

describe("style tables", () => {
  it("covers every tier and priority factor", () => {
    expect(Object.keys(TIER_STYLE).sort()).toEqual(["P1", "P2", "P3"]);
    const factors = ["risk", "recurrence", "water", "size", "age", "community"];
    for (const f of factors) {
      expect(FACTOR_COLORS[f]).toMatch(/^#/);
      expect(FACTOR_LABELS[f]).toBeTruthy();
    }
  });
});
