"use client";

import { useEffect, useState } from "react";
import QRCode from "qrcode";
import { api, unwrap } from "@/lib/api";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Banner, FormError, StateView } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";
import { useSession } from "@/features/session/use-session";
import styles from "./joining.module.css";

/** USR-3, USR-5: the gym code, its link and a printable QR poster. Replacing the code or
 * switching it off stops the old one at once, printed posters included. */
export function JoinCodeCard() {
  const { activeGym } = useSession();
  const joinCode = useApi(async () => unwrap(await api.GET("/api/v1/gym/code")), []);
  const [poster, setPoster] = useState<string | null>(null);
  const [isCopied, setIsCopied] = useState(false);
  const { isBusy, error, run } = useFormAction();
  const link = joinCode.data?.link;

  useEffect(() => {
    if (!link) return;
    let isCurrent = true;
    void QRCode.toDataURL(link, { margin: 2, width: 320 }).then((url) => {
      if (isCurrent) setPoster(url);
    });
    return () => {
      isCurrent = false;
    };
  }, [link]);

  async function replace() {
    if (!window.confirm(t("join_code.confirm_replace"))) return;
    const done = await run(async () => unwrap(await api.POST("/api/v1/gym/code/replace")));
    if (done) joinCode.reload();
  }

  async function switchTo(isOn: boolean) {
    const done = await run(async () =>
      unwrap(await api.PUT("/api/v1/gym/code", { body: { is_on: isOn } })),
    );
    if (done) joinCode.reload();
  }

  async function copyLink(text: string) {
    await navigator.clipboard.writeText(text);
    setIsCopied(true);
  }

  return (
    <Card className="stack">
      <h2>{t("join_code.title")}</h2>
      <StateView loadable={joinCode}>
        {(view) => (
          <>
            {!view.is_on && <Banner tone="warn">{t("join_code.is_off")}</Banner>}
            <p>
              {t("join_code.code_is")} <strong className={styles.code}>{view.code}</strong>
            </p>
            <p className="muted small">{view.link}</p>
            <FormError error={error} />
            <div className="row">
              <Button variant="secondary" onClick={() => void copyLink(view.link)}>
                {isCopied ? t("join_code.copied") : t("join_code.copy_link")}
              </Button>
              <Button variant="secondary" onClick={() => window.print()} disabled={!view.is_on}>
                {t("join_code.print_poster")}
              </Button>
              <Button variant="secondary" onClick={() => void replace()} disabled={isBusy}>
                {t("join_code.replace")}
              </Button>
              <Button
                variant="secondary"
                onClick={() => void switchTo(!view.is_on)}
                disabled={isBusy}
              >
                {view.is_on ? t("join_code.switch_off") : t("join_code.switch_on")}
              </Button>
            </div>
            {poster && view.is_on && (
              <div className={`${styles.poster} print-area`}>
                <strong className={styles.posterGym}>{activeGym?.name}</strong>
                <span>{t("join_code.poster_scan")}</span>
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={poster} width={320} height={320} alt={t("join_code.poster_alt")} />
                <span>{t("join_code.poster_or_code", { code: view.code })}</span>
              </div>
            )}
          </>
        )}
      </StateView>
    </Card>
  );
}
