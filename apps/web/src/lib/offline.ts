"use client";

import { useEffect } from "react";
import { useCookieChoice } from "./cookie-choice";

/** The caches of public/app-sw.js. The personal one holds the person's own API answers. */
const PERSONAL_CACHE = "gymee-personal-v1";
const CACHES = ["gymee-app-v1", "gymee-library-v1", PERSONAL_CACHE];

/** EXL-7: keep training screens working offline, once the person has accepted that on this
 * device. Production builds only: in development the worker would hold on to files that
 * change on every save. */
export function useOfflineCopies(): void {
  const isAllowed = useCookieChoice() === "accepted";
  useEffect(() => {
    if (!isAllowed || process.env.NODE_ENV !== "production" || !("serviceWorker" in navigator))
      return;
    navigator.serviceWorker.register("/app-sw.js", { scope: "/" }).catch(() => undefined);
  }, [isAllowed]);
}

/** Take the offline copies off this device, and the worker that makes them. A page keeps its
 * worker until it is loaded again, so it is loaded again, and the copies go then. */
export async function removeOfflineCopies(): Promise<void> {
  if ("serviceWorker" in navigator) {
    // The entrance screen's worker has its own scope, so this never finds it.
    const worker = await navigator.serviceWorker.getRegistration("/");
    if (await worker?.unregister()) return window.location.reload();
  }
  if ("caches" in window) await Promise.all(CACHES.map((name) => caches.delete(name)));
}

/** On signing out or deleting the account, no copy of the person's own data stays on the
 * device. The full page load that follows clears the phone app's files (PhoneApp). */
export async function clearPersonalCopies(): Promise<void> {
  if ("caches" in window) await caches.delete(PERSONAL_CACHE);
}
