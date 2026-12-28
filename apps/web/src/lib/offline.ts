"use client";

import { useEffect } from "react";

/** The cache that holds the person's own API answers; see public/app-sw.js. */
const PERSONAL_CACHE = "gymee-personal-v1";

/** EXL-7: keep training screens working offline. Production builds only: in development
 * the worker would hold on to files that change on every save. */
export function useOfflineCopies(): void {
  useEffect(() => {
    if (process.env.NODE_ENV !== "production" || !("serviceWorker" in navigator)) return;
    navigator.serviceWorker.register("/app-sw.js", { scope: "/" }).catch(() => undefined);
  }, []);
}

/** On signing out or deleting the account, no copy of the person's own data stays on the
 * device. The full page load that follows clears the phone app's files (PhoneApp). */
export async function clearPersonalCopies(): Promise<void> {
  if ("caches" in window) await caches.delete(PERSONAL_CACHE);
}
