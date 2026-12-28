"use client";

import { isPhoneApp } from "@/lib/phone-app";
import { t } from "@/lib/i18n";
import styles from "./auth.module.css";

/**
 * PAY-6: the phone app opens the payment page in the phone's browser, which then lands here:
 * the person is signed in to the app, not to the website. This leads them back. The link
 * names the app, so no other app can answer it, and opens this page again without the app.
 */
export function BackToAppNotice({ next }: { next: string }) {
  const isAfterPaying = next.includes("paid=");
  if (isPhoneApp || !isAfterPaying || !/Android/.test(navigator.userAgent)) return null;
  const ifNotInstalled = encodeURIComponent(window.location.href);
  return (
    <p role="status" className={styles.notice}>
      {t("login.paid_from_app")}{" "}
      <a
        href={`intent://open#Intent;scheme=jymee;package=com.jymee.app;S.browser_fallback_url=${ifNotInstalled};end`}
      >
        {t("login.back_to_app")}
      </a>
    </p>
  );
}
