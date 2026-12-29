"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useId, useState } from "react";
import { saveCookieChoice, useCookieChoice } from "@/lib/cookie-choice";
import { t } from "@/lib/i18n";
import { removeOfflineCopies } from "@/lib/offline";
import { Button } from "./button";
import { Dialog } from "./dialog";
import styles from "./ui.module.css";

/** What is asked, and two answers of the same look and size: neither may be pushed (India's
 * dark-pattern guidelines; California's CCPA rules, section 7004). */
function Question({ onDone }: { onDone?: () => void }) {
  function answer(choice: "accepted" | "rejected") {
    saveCookieChoice(choice);
    onDone?.();
  }
  return (
    <div className={styles.cookieQuestion}>
      <p>
        {t("cookies.body")}{" "}
        <Link href="/privacy#cookies" onClick={onDone}>
          {t("cookies.more")}
        </Link>
      </p>
      <div className={styles.cookieAnswers}>
        <Button onClick={() => answer("accepted")}>{t("cookies.accept")}</Button>
        <Button onClick={() => answer("rejected")}>{t("cookies.reject")}</Button>
      </div>
    </div>
  );
}

/** Asks once on every device, on whichever screen is opened first, and again after a year.
 * It never blocks the page. Until the person accepts, nothing optional stays on the device.
 * Mounted once, by the root layout. */
export function CookieQuestion() {
  const titleId = useId();
  const choice = useCookieChoice();
  // The screen at a gym's door is the gym's device: no visitor may answer for it, and it
  // keeps only what check-in needs.
  const isGymDevice = usePathname().startsWith("/entrance");
  useEffect(() => {
    // It fails only where the browser blocks storage, and then there are no copies.
    if (choice !== undefined && choice !== "accepted") removeOfflineCopies().catch(() => undefined);
  }, [choice]);
  if (choice !== null || isGymDevice) return null;
  return (
    <section className={styles.cookies} aria-labelledby={titleId} data-cookie-question>
      <h2 id={titleId}>{t("cookies.title")}</h2>
      <Question />
    </section>
  );
}

/** Opens the question again, so that changing the answer is as easy as giving it. Never inside
 * a <p>: a dialog may not stand in one, and the browser would take it out. */
export function CookieSettings() {
  const choice = useCookieChoice();
  const [isOpen, setIsOpen] = useState(false);
  return (
    <>
      <button type="button" className="link-button" onClick={() => setIsOpen(true)}>
        {t("cookies.settings")}
      </button>
      <Dialog open={isOpen} onClose={() => setIsOpen(false)} title={t("cookies.title")}>
        {choice && <p className="muted">{t(`cookies.now_${choice}`)}</p>}
        <Question onDone={() => setIsOpen(false)} />
      </Dialog>
    </>
  );
}

/** The links every screen ends with. */
export function LegalLinks() {
  return (
    <div className={styles.legal}>
      <Link href="/privacy">{t("shell.privacy_notice")}</Link>
      <CookieSettings />
    </div>
  );
}
