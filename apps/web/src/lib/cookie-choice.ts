"use client";

import { useSyncExternalStore } from "react";
import { todayIso } from "./dates";

/** Whether this device may keep what jymee can do without: the offline copies (offline.ts).
 * `null`: not answered yet, or a year ago, so nothing optional is kept. */
export type CookieChoice = "accepted" | "rejected" | null;

const KEY = "gymee.cookie-choice";
const CHANGED = "gymee:cookie-choice";

/** The answer saved as `accepted:2026-12-29`, for one year. California's rules let a site ask
 * again after a "no" only a year later; a "yes" lasts no longer. */
export function choiceFrom(saved: string | null, today: string): CookieChoice {
  const match = /^(accepted|rejected):(\d{4})(-\d{2}-\d{2})$/.exec(saved ?? "");
  if (!match || today >= `${Number(match[2]) + 1}${match[3]}`) return null;
  return match[1] as CookieChoice;
}

/** A browser that blocks all storage throws here. Nothing can be kept in it, so it counts as a
 * no and the question, whose answer it could not keep either, stays away. */
function savedChoice(): CookieChoice {
  try {
    return choiceFrom(window.localStorage.getItem(KEY), todayIso());
  } catch {
    return "rejected";
  }
}

function subscribe(onChange: () => void): () => void {
  window.addEventListener(CHANGED, onChange);
  // Another tab of the same browser.
  window.addEventListener("storage", onChange);
  return () => {
    window.removeEventListener(CHANGED, onChange);
    window.removeEventListener("storage", onChange);
  };
}

/** This device's answer, the same on every open screen. Undefined until the page has read it. */
export function useCookieChoice(): CookieChoice | undefined {
  return useSyncExternalStore(subscribe, savedChoice, () => undefined);
}

export function saveCookieChoice(choice: "accepted" | "rejected"): void {
  try {
    window.localStorage.setItem(KEY, `${choice}:${todayIso()}`);
  } catch {
    return; // Storage is blocked, so the answer stays a no (savedChoice).
  }
  window.dispatchEvent(new Event(CHANGED));
}
