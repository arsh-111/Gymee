"use client";

import { CloudOff, Leaf } from "lucide-react";
import { t } from "@/lib/i18n";
import type { ApiError } from "@/lib/api";
import type { Loadable } from "@/lib/use-api";
import { useOnline } from "@/lib/use-api";
import { Button } from "./button";
import styles from "./ui.module.css";

/**
 * Loading, error and offline states for a screen (B7). Empty states are passed by the
 * screen because only it knows what to do next.
 */
export function StateView<T>({
  loadable,
  isEmpty,
  empty,
  children,
}: {
  loadable: Loadable<T>;
  isEmpty?: (data: T) => boolean;
  empty?: React.ReactNode;
  children: (data: T) => React.ReactNode;
}) {
  const isOnline = useOnline();
  const { data, error, isLoading, reload } = loadable;
  if (data === undefined && isLoading) {
    return (
      <div role="status" aria-live="polite">
        <span className="visually-hidden">{t("common.loading")}</span>
        <div className={styles.skeletons} aria-hidden="true">
          <div className={styles.skeleton} />
          <div className={styles.skeleton} />
        </div>
      </div>
    );
  }
  if (data === undefined && error)
    return <ErrorState error={error} onRetry={reload} offline={!isOnline} />;
  if (data === undefined) return null;
  if (isEmpty?.(data)) {
    return (
      <div className={styles.state}>
        <span className={styles.stateMark} aria-hidden="true">
          <Leaf size={26} />
        </span>
        {empty}
      </div>
    );
  }
  return (
    <>
      {!isOnline && <Banner tone="warn">{t("common.offline_banner")}</Banner>}
      {children(data)}
    </>
  );
}

export function ErrorState({
  error,
  onRetry,
  offline = false,
}: {
  error: ApiError;
  onRetry: () => void;
  offline?: boolean;
}) {
  return (
    <div className={styles.state} role="alert">
      <span className={styles.stateMark} aria-hidden="true">
        <CloudOff size={26} />
      </span>
      <p>{offline ? t("common.offline_error") : error.userMessage}</p>
      <Button onClick={onRetry}>{t("common.try_again")}</Button>
    </div>
  );
}

export function Banner({
  tone,
  ref,
  children,
}: {
  tone: "ok" | "warn" | "bad";
  ref?: React.Ref<HTMLDivElement>;
  children: React.ReactNode;
}) {
  const toneClass = { ok: styles.bannerOk, warn: styles.bannerWarn, bad: styles.bannerBad }[tone];
  return (
    <div
      ref={ref}
      className={`${styles.banner} ${toneClass}`}
      role={tone === "bad" ? "alert" : "status"}
    >
      {children}
    </div>
  );
}

// Outside the component, so it runs when an error appears and not at every key press after it.
function bringIntoView(element: HTMLElement | null) {
  element?.scrollIntoView({ block: "nearest" });
}

/** Why the last action failed. On a phone a form can be longer than the screen, and the button
 * far below this, so it comes into view by itself. */
export function FormError({ error }: { error: ApiError | null | undefined }) {
  if (!error) return null;
  return (
    <Banner tone="bad" ref={bringIntoView}>
      {error.userMessage}
    </Banner>
  );
}
