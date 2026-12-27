"use client";

import type { components } from "@gymee/api-client";
import { api, unwrap } from "@/lib/api";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import styles from "./auth.module.css";

export type GoogleStatus = components["schemas"]["GoogleStatus"];

/** AUTH-7: whether Google sign-in is offered, and the Google account waiting for the
 * person to confirm their number (held by the server in a cookie this page cannot read). */
export function useGoogleStatus(): GoogleStatus | undefined {
  return useApi(async () => unwrap(await api.GET("/api/v1/auth/google")), []).data;
}

/**
 * AUTH-7: "Continue with Google". A plain link: the server sends the browser on to Google
 * and back, so no Google script runs on our pages. Shown only when the server offers it.
 */
export function GoogleButton({
  next,
  status,
}: {
  next: string | null;
  status: GoogleStatus | undefined;
}) {
  if (!status?.is_available) return null;
  const query = next ? `?next=${encodeURIComponent(next)}` : "";
  return (
    <a className={styles.google} href={`/api/v1/auth/google/start${query}`}>
      <GoogleMark />
      {t("google.continue")}
    </a>
  );
}

/** What happened at Google, from the `google=` the server put in the address. */
export function GoogleNotice({
  outcome,
  status,
}: {
  outcome: string | null;
  status: GoogleStatus | undefined;
}) {
  if (outcome === "confirm" && status) {
    const message = !status.is_waiting
      ? t("google.expired")
      : status.pending_email
        ? t("google.confirm_number", { email: status.pending_email })
        : t("google.confirm_number_plain");
    return (
      <p role="status" className={styles.notice}>
        {message}
      </p>
    );
  }
  if (outcome === "failed" || outcome === "cancelled") {
    return (
      <p role="alert" className={styles.notice}>
        {t(outcome === "failed" ? "google.failed" : "google.cancelled")}
      </p>
    );
  }
  if (outcome === "password_required") {
    return (
      <p role="alert" className={styles.notice}>
        {t("login.use_password")}
      </p>
    );
  }
  return null;
}

/** Google's "G", drawn as its brand guidelines ask for the sign-in button. */
function GoogleMark() {
  return (
    <svg aria-hidden="true" width="18" height="18" viewBox="0 0 48 48">
      <path
        fill="#EA4335"
        d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z"
      />
      <path
        fill="#4285F4"
        d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z"
      />
      <path
        fill="#FBBC05"
        d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z"
      />
      <path
        fill="#34A853"
        d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z"
      />
    </svg>
  );
}
