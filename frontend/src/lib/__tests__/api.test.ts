import { afterEach, describe, expect, it, vi } from "vitest";
import { API_BASE, apiGet, apiUrl } from "@/lib/api";

describe("apiUrl", () => {
  it("joins paths onto the API base", () => {
    expect(apiUrl("/api/health")).toBe(`${API_BASE}/api/health`);
    expect(apiUrl("api/health")).toBe(`${API_BASE}/api/health`);
  });
  it("encodes params and skips undefined", () => {
    const u = new URL(apiUrl("/api/scenario/optimize", { budget_inr: 150000, ward: undefined, q: "a b" }));
    expect(u.searchParams.get("budget_inr")).toBe("150000");
    expect(u.searchParams.has("ward")).toBe(false);
    expect(u.searchParams.get("q")).toBe("a b");
  });
});

describe("apiGet", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("returns parsed JSON on success", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ ok: 1 }), { status: 200 })));
    await expect(apiGet<{ ok: number }>("/x")).resolves.toEqual({ ok: 1 });
  });

  it("surfaces the backend error detail", async () => {
    vi.stubGlobal("fetch", vi.fn(async () =>
      new Response(JSON.stringify({ error: "http_error", detail: "Dump NOPE not found" }), { status: 404 })));
    await expect(apiGet("/api/dumps/NOPE")).rejects.toThrow("Dump NOPE not found");
  });

  it("falls back to the status line for non-JSON errors", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response("boom", { status: 500, statusText: "Server Error" })));
    await expect(apiGet("/x")).rejects.toThrow("500 Server Error");
  });
});
