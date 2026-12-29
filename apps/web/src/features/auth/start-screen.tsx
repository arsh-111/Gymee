"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { homeFor } from "@/features/session/use-session";
import { api, getActiveGymId, unwrap } from "@/lib/api";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { ErrorState } from "@/components/ui/state-view";
import styles from "./auth.module.css";

/** Where the phone app and the installed website open: on to the person's own home, or to
 * signing in. */
export function StartScreen() {
  const router = useRouter();
  const me = useApi(async () => unwrap(await api.GET("/api/v1/me")), []);
  const isSignedOut = me.error?.status === 401;

  useEffect(() => {
    // Replaced, not added: going back from home must leave the app, not come here again.
    if (isSignedOut) router.replace("/login");
    else if (me.data) router.replace(homeFor(me.data, getActiveGymId()));
  }, [isSignedOut, me.data, router]);

  return (
    <main className={styles.start}>
      {me.error && !isSignedOut ? (
        <ErrorState error={me.error} onRetry={me.reload} />
      ) : (
        <>
          {/* eslint-disable-next-line @next/next/no-img-element -- a tiny SVG needs no resizing */}
          <img src="/icon.svg" alt="" width={96} height={96} />
          <p role="status" className="visually-hidden">
            {t("common.loading")}
          </p>
        </>
      )}
    </main>
  );
}
