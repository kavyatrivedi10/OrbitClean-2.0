"use client";

import { useCallback, useSyncExternalStore } from "react";

const KEY = "oc-theme";
const EVENT = "oc-theme-change";

function subscribe(cb: () => void) {
  window.addEventListener("storage", cb);
  window.addEventListener(EVENT, cb);
  return () => {
    window.removeEventListener("storage", cb);
    window.removeEventListener(EVENT, cb);
  };
}

/**
 * Dark-mode preference persisted in localStorage.
 * Uses useSyncExternalStore so the server render (always light) and the first
 * client render agree — no hydration mismatch — then React switches to the
 * stored value.
 */
export function useTheme(): [boolean, () => void] {
  const dark = useSyncExternalStore(
    subscribe,
    () => localStorage.getItem(KEY) === "dark",
    () => false,
  );
  const toggle = useCallback(() => {
    localStorage.setItem(KEY, localStorage.getItem(KEY) === "dark" ? "light" : "dark");
    window.dispatchEvent(new Event(EVENT));
  }, []);
  return [dark, toggle];
}
