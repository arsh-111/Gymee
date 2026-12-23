"use client";

import { useCallback, useEffect, useEffectEvent, useState, useSyncExternalStore } from "react";
import { ApiError } from "@/lib/api";

export type Loadable<T> = {
  data: T | undefined;
  error: ApiError | undefined;
  isLoading: boolean;
  reload: () => void;
};

type Settled<T> = { key: string; data?: T; error?: ApiError };

/**
 * Load data for a screen. `refreshMs` re-reads it while the screen is open, which is
 * how a saved fee reaches open screens within one minute (MEM-12).
 */
export function useApi<T>(
  load: () => Promise<T>,
  deps: readonly unknown[],
  options: { refreshMs?: number; enabled?: boolean } = {},
): Loadable<T> {
  const { refreshMs, enabled = true } = options;
  const [version, setVersion] = useState(0);
  const [settled, setSettled] = useState<Settled<T>>({ key: "" });
  const [lastGood, setLastGood] = useState<T>();
  const key = JSON.stringify([deps, version]);
  const runLoad = useEffectEvent(load);

  useEffect(() => {
    if (!enabled) return;
    let isCurrent = true;
    runLoad()
      .then((data) => {
        if (!isCurrent) return;
        setLastGood(data);
        setSettled({ key, data });
      })
      .catch((caught: unknown) => {
        if (!isCurrent) return;
        const error = caught instanceof ApiError ? caught : new ApiError(0, "network_error", null);
        setSettled({ key, error });
      });
    return () => {
      isCurrent = false;
    };
  }, [key, enabled]);

  useEffect(() => {
    if (!refreshMs || !enabled) return;
    const timer = window.setInterval(() => setVersion((v) => v + 1), refreshMs);
    const onFocus = () => setVersion((v) => v + 1);
    window.addEventListener("focus", onFocus);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener("focus", onFocus);
    };
  }, [refreshMs, enabled]);

  const reload = useCallback(() => setVersion((v) => v + 1), []);
  const isSettled = settled.key === key;
  return {
    // Keep showing the last good data while a refresh runs, so screens do not flash.
    data: isSettled && settled.data !== undefined ? settled.data : lastGood,
    error: isSettled ? settled.error : undefined,
    isLoading: enabled && !isSettled,
    reload,
  };
}

function subscribeOnline(onChange: () => void): () => void {
  window.addEventListener("online", onChange);
  window.addEventListener("offline", onChange);
  return () => {
    window.removeEventListener("online", onChange);
    window.removeEventListener("offline", onChange);
  };
}

export function useOnline(): boolean {
  return useSyncExternalStore(
    subscribeOnline,
    () => navigator.onLine,
    () => true,
  );
}
