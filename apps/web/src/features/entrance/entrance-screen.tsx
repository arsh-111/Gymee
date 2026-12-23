"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { formatDateTime } from "@/lib/dates";
import { t } from "@/lib/i18n";
import { checkScan, type Verdict } from "./check-scan";
import { EntranceStore } from "./entrance-store";
import {
  deviceApi,
  isCancelledError,
  isNotSetUpError,
  nextRetryDelayMs,
  syncMemberList,
  SYNC_EVERY_MS,
  uploadWaiting,
  withUploadLock,
} from "./entrance-sync";
import { QrCamera } from "./qr-camera";
import { ScanResult } from "./scan-result";
import styles from "./entrance.module.css";

const RESULT_MS = 3_000; // "Shows the member's name, photo and days left for three seconds."
const SAME_CODE_MS = 10_000; // The camera reads one code many times a second.
const WARN_AFTER_MS = 24 * 3_600_000; // B8: warn staff after 24 hours without an update.
const HIDE_NAMES_AFTER_MS = 7 * 24 * 3_600_000; // After 7 days, hide names and photos.
const DEFAULT_MAX_AGE = 60;

type Phase = "loading" | "not_set_up" | "cancelled" | "ready";
type Health = { isOnline: boolean; waiting: number; lastSyncAt: number | null; isStale: boolean };

/** Read a pairing token from `#pair=...` once and remove it from the address bar. The
 * fragment never reaches a server or its logs. */
function takePairingToken(): string | null {
  const match = /pair=([A-Za-z0-9_-]+)/.exec(window.location.hash);
  if (!match) return null;
  window.history.replaceState(null, "", window.location.pathname);
  return match[1]!;
}

/** B8: keep the app's files so the screen opens with no internet after a restart. */
function installOfflineCopy(): void {
  if (!("serviceWorker" in navigator)) return;
  void navigator.serviceWorker
    .register("/entrance-sw.js", { scope: "/entrance" })
    .then(async () => {
      const ready = await navigator.serviceWorker.ready;
      const files = performance
        .getEntriesByType("resource")
        .map((entry) => entry.name)
        .filter((url) => new URL(url).origin === location.origin && !url.includes("/api/"));
      ready.active?.postMessage({ cache: [location.pathname, ...files] });
    });
  void navigator.storage?.persist?.(); // Less likely to be cleared when space is low.
}

/** ATT-1 to ATT-14: the entrance device. Scans are checked against the saved list and
 * saved before the answer shows, online or offline; uploads run in the background. */
export function EntranceScreen() {
  const storeRef = useRef<EntranceStore | null>(null);
  const [store, setStore] = useState<EntranceStore | null>(null);
  const tokenRef = useRef<string | null>(null);
  const [phase, setPhase] = useState<Phase>("loading");
  const [health, setHealth] = useState<Health>({
    isOnline: true,
    waiting: 0,
    lastSyncAt: null,
    isStale: false,
  });
  const [result, setResult] = useState<{ verdict: Verdict; hideNames: boolean } | null>(null);
  const lastCode = useRef<{ text: string; at: number } | null>(null);
  const retry = useRef({ attempt: 0, timer: 0 });
  // Lets a retry call the latest syncNow without syncNow naming itself.
  const syncAgain = useRef<(withList: boolean) => Promise<void>>(async () => undefined);

  const refreshHealth = useCallback(async (isOnline?: boolean) => {
    const store = storeRef.current;
    if (!store) return;
    const waiting = await store.countScans();
    const lastSyncAt = (await store.getState<number>("lastSyncAt")) ?? null;
    const isStale = lastSyncAt !== null && Date.now() - lastSyncAt > WARN_AFTER_MS;
    setHealth((h) => ({ isOnline: isOnline ?? h.isOnline, waiting, lastSyncAt, isStale }));
  }, []);

  const syncNow = useCallback(
    async (withList: boolean) => {
      const store = storeRef.current;
      const token = tokenRef.current;
      if (!store || !token) return;
      const api = deviceApi(token);
      window.clearTimeout(retry.current.timer);
      try {
        await withUploadLock(async () => {
          await uploadWaiting(store, api);
        });
        if (withList) await syncMemberList(store, api);
        retry.current.attempt = 0;
        await refreshHealth(true);
      } catch (error) {
        if (isCancelledError(error)) {
          await store.eraseMembers();
          await store.setState("isCancelled", true);
          return setPhase("cancelled");
        }
        if (isNotSetUpError(error)) return setPhase("not_set_up");
        await refreshHealth(false);
        const delay = nextRetryDelayMs(retry.current.attempt++);
        retry.current.timer = window.setTimeout(() => void syncAgain.current(withList), delay);
      }
    },
    [refreshHealth],
  );

  useEffect(() => {
    syncAgain.current = syncNow;
  }, [syncNow]);

  useEffect(() => {
    let isActive = true;
    let opened: EntranceStore | null = null;
    void (async () => {
      opened = await EntranceStore.open();
      if (!isActive) return opened.close();
      storeRef.current = opened;
      setStore(opened);
      const paired = takePairingToken();
      if (paired) {
        await opened.setState("token", paired);
        await opened.setState("isCancelled", false);
      }
      tokenRef.current = (await opened.getState<string>("token")) ?? null;
      if (!tokenRef.current) return setPhase("not_set_up");
      if (await opened.getState<boolean>("isCancelled")) return setPhase("cancelled");
      setPhase("ready");
      installOfflineCopy();
      await refreshHealth(navigator.onLine);
      void syncNow(true);
    })();
    const onOnline = () => void syncNow(true);
    const onOffline = () => void refreshHealth(false);
    window.addEventListener("online", onOnline);
    window.addEventListener("offline", onOffline);
    const every = window.setInterval(() => void syncNow(true), SYNC_EVERY_MS);
    const retryState = retry.current;
    return () => {
      isActive = false;
      window.removeEventListener("online", onOnline);
      window.removeEventListener("offline", onOffline);
      window.clearInterval(every);
      window.clearTimeout(retryState.timer);
      opened?.close();
    };
  }, [refreshHealth, syncNow]);

  useEffect(() => {
    if (!result) return;
    const timer = window.setTimeout(() => setResult(null), RESULT_MS);
    return () => window.clearTimeout(timer);
  }, [result]);

  const handleCode = useCallback(
    async (text: string) => {
      const store = storeRef.current;
      if (!store || !text.trim()) return;
      const now = Date.now();
      if (lastCode.current?.text === text && now - lastCode.current.at < SAME_CODE_MS) return;
      lastCode.current = { text, at: now };
      const offset = (await store.getState<number>("clockOffsetMs")) ?? 0;
      const maxAge = (await store.getState<number>("codeMaxAgeSeconds")) ?? DEFAULT_MAX_AGE;
      const verdict = await checkScan(store, text, now + offset, maxAge);
      const lastSyncAt = (await store.getState<number>("lastSyncAt")) ?? 0;
      setResult({ verdict, hideNames: now - lastSyncAt > HIDE_NAMES_AFTER_MS });
      await refreshHealth();
      if (verdict.kind === "recorded") void syncNow(false);
    },
    [refreshHealth, syncNow],
  );

  if (phase === "loading") return <main className={styles.page} aria-busy="true" />;
  if (phase !== "ready") {
    return (
      <main className={styles.page}>
        <div className={styles.notice}>
          <h1>
            {t(phase === "cancelled" ? "entrance.cancelled_title" : "entrance.not_set_up_title")}
          </h1>
          <p>{t(phase === "cancelled" ? "entrance.cancelled_body" : "entrance.not_set_up_body")}</p>
        </div>
      </main>
    );
  }
  return (
    <main className={styles.page}>
      <DeviceStatus health={health} />
      {result ? (
        <ScanResult
          verdict={result.verdict}
          hideNames={result.hideNames}
          store={store}
          onDone={() => setResult(null)}
        />
      ) : (
        <div className={styles.ready}>
          <h1>{t("entrance.ready_title")}</h1>
          <p className={styles.lead}>{t("entrance.ready_body")}</p>
          <QrCamera onCode={(text) => void handleCode(text)} />
        </div>
      )}
      <CodeInput onCode={(text) => void handleCode(text)} />
    </main>
  );
}

/** ATT-13: online or offline, scans waiting and the last update time. */
function DeviceStatus({ health }: { health: Health }) {
  const { isStale } = health;
  return (
    <div className={styles.status} role="status">
      <span className={health.isOnline ? styles.online : styles.offline}>
        {t(health.isOnline ? "entrance.online" : "entrance.offline")}
      </span>
      <span>{t("entrance.waiting", { count: health.waiting })}</span>
      <span className={isStale ? styles.stale : undefined}>
        {health.lastSyncAt
          ? t(isStale ? "entrance.list_old" : "entrance.updated", {
              time: formatDateTime(new Date(health.lastSyncAt).toISOString()),
            })
          : t("entrance.never_updated")}
      </span>
    </div>
  );
}

/** A USB QR scanner, and in Release 2 an RFID reader (ATT-7), types the code and Enter. */
function CodeInput({ onCode }: { onCode: (text: string) => void }) {
  const [text, setText] = useState("");
  return (
    <form
      className={styles.codeForm}
      onSubmit={(event) => {
        event.preventDefault();
        onCode(text);
        setText("");
      }}
    >
      <label htmlFor="entrance-code">{t("entrance.code_label")}</label>
      <input
        id="entrance-code"
        className={styles.codeInput}
        value={text}
        onChange={(event) => setText(event.target.value)}
        autoComplete="off"
        autoFocus
      />
    </form>
  );
}
