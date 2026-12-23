"use client";

import { useEffect, useState } from "react";
import { t } from "@/lib/i18n";
import { Button } from "@/components/ui/button";
import type { Verdict } from "./check-scan";
import type { EntranceStore } from "./entrance-store";
import styles from "./entrance.module.css";

function usePhoto(store: EntranceStore | null, key: string | null | undefined): string | null {
  const [url, setUrl] = useState<string | null>(null);
  useEffect(() => {
    if (!store || !key) return;
    let objectUrl: string | null = null;
    void store.getPhoto(key).then((blob) => {
      if (!blob) return;
      objectUrl = URL.createObjectURL(blob);
      setUrl(objectUrl);
    });
    return () => {
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [store, key]);
  return url;
}

function headline(verdict: Verdict): { tone: string; title: string; body: string } {
  if (verdict.kind === "old_code") {
    return { tone: styles.bad!, title: t("entrance.old_code"), body: t("entrance.old_code_body") };
  }
  if (verdict.kind === "forged" || verdict.kind === "not_a_code") {
    return {
      tone: styles.bad!,
      title: t("entrance.not_valid"),
      body: t("entrance.not_valid_body"),
    };
  }
  if (!verdict.member) {
    return { tone: styles.unknown!, title: t("entrance.recorded"), body: t("entrance.see_desk") };
  }
  if (verdict.status === "expired") {
    // B7: the accent colour is kept for this screen, so the front desk notices it.
    return {
      tone: styles.expired!,
      title: t("entrance.expired"),
      body: t("entrance.expired_body"),
    };
  }
  const days = verdict.daysLeft ?? 0;
  const body =
    verdict.status === "frozen"
      ? t("entrance.frozen")
      : days === 0
        ? t("entrance.ends_today")
        : t("entrance.days_left", { count: days });
  return {
    tone: verdict.status === "due" ? styles.due! : styles.ok!,
    title: t("entrance.welcome"),
    body,
  };
}

/** The answer to one scan, shown for three seconds. A recorded scan is already saved. */
export function ScanResult({
  verdict,
  hideNames,
  store,
  onDone,
}: {
  verdict: Verdict;
  hideNames: boolean;
  store: EntranceStore | null;
  onDone: () => void;
}) {
  const member = verdict.kind === "recorded" && !hideNames ? verdict.member : null;
  const photo = usePhoto(store, member?.photo_key);
  const { tone, title, body } = headline(verdict);
  return (
    <section className={`${styles.result} ${tone}`} aria-live="assertive">
      {member && (
        <>
          {photo ? (
            // The photo comes from the device's own saved list, offline, as a blob URL.
            // eslint-disable-next-line @next/next/no-img-element
            <img
              className={styles.photo}
              src={photo}
              alt={t("entrance.photo_of", { name: member.name })}
            />
          ) : (
            <div className={styles.photo} aria-hidden="true" />
          )}
          <p className={styles.name}>{member.name}</p>
        </>
      )}
      <h1>{title}</h1>
      <p className={styles.lead}>{body}</p>
      <Button variant="secondary" onClick={onDone}>
        {t("entrance.next")}
      </Button>
    </section>
  );
}
