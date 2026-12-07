"use client";

import { useCallback, useEffect, useState } from "react";

export const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export function apiUrl(path: string, params?: Record<string, string | number | undefined>): string {
  const url = new URL(path.startsWith("/") ? path : `/${path}`, API_BASE);
  for (const [k, v] of Object.entries(params ?? {})) {
    if (v !== undefined) url.searchParams.set(k, String(v));
  }
  return url.toString();
}

export async function apiGet<T>(path: string, params?: Record<string, string | number | undefined>, timeoutMs = 6000): Promise<T> {
  const res = await fetch(apiUrl(path, params), { signal: AbortSignal.timeout(timeoutMs) });
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`;
    try {
      const body = await res.json();
      if (body?.detail) detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch { /* non-JSON error body */ }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export interface ApiState<T> {
  data: T | null;
  error: string | null;
  loading: boolean;
  reload: () => void;
}

/**
 * Fetch a backend endpoint with loading + error state.
 * Re-fetches whenever `path` or any `params` value changes.
 */
export function useApi<T>(path: string, params?: Record<string, string | number | undefined>, pollMs?: number): ApiState<T> {
  const key = apiUrl(path, params);
  const [state, setState] = useState<{ key: string; data: T | null; error: string | null }>({ key: "", data: null, error: null });
  const [nonce, setNonce] = useState(0);

  useEffect(() => {
    let alive = true;
    const run = () =>
      fetch(key, { signal: AbortSignal.timeout(6000) })
        .then(async (r) => {
          const body = await r.json().catch(() => null);
          if (!r.ok) throw new Error(body?.detail ? String(body.detail) : `${r.status}`);
          return body as T;
        })
        .then((data) => { if (alive) setState({ key, data, error: null }); })
        .catch((e: unknown) => {
          if (!alive) return;
          const msg = e instanceof Error ? e.message : String(e);
          setState((s) => ({ key, data: s.key === key ? s.data : null, error: msg || "Request failed" }));
        });
    run();
    const id = pollMs ? setInterval(run, pollMs) : undefined;
    return () => { alive = false; if (id) clearInterval(id); };
  }, [key, nonce, pollMs]);

  const reload = useCallback(() => setNonce((n) => n + 1), []);
  const fresh = state.key === key;
  return {
    data: fresh ? state.data : null,
    error: fresh ? state.error : null,
    loading: !fresh,
    reload,
  };
}
