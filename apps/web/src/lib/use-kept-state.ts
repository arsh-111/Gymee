"use client";

import { useState } from "react";

const kept = new Map<string, unknown>();

/** Like useState, for a form the person may leave and come back to, to read the privacy notice
 * for example. Kept in memory only: signing in or out loads the page anew and forgets it. */
export function useKeptState<T>(key: string, initial: T): [T, (value: T) => void] {
  const [value, setValue] = useState<T>(() => (kept.has(key) ? (kept.get(key) as T) : initial));
  function keep(next: T) {
    kept.set(key, next);
    setValue(next);
  }
  return [value, keep];
}
