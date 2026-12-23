"use client";

import { useState } from "react";
import QRCode from "qrcode";
import { api, unwrap } from "@/lib/api";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Banner, FormError } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";
import styles from "./attendance.module.css";

/** MEM-8: print or replace a member's QR card. The server keeps only the card's hash,
 * so the code is shown once; printing again makes a new card and stops the old one. */
export function PrintCard({ memberId }: { memberId: string }) {
  const member = useApi(
    async () =>
      unwrap(
        await api.GET("/api/v1/members/{member_id}", { params: { path: { member_id: memberId } } }),
      ),
    [memberId],
  );
  const [image, setImage] = useState<string | null>(null);
  const { isBusy, error, run } = useFormAction();

  async function issue() {
    if (!window.confirm(t("card.confirm"))) return;
    const card = await run(async () =>
      unwrap(
        await api.POST("/api/v1/members/{member_id}/card", {
          params: { path: { member_id: memberId } },
        }),
      ),
    );
    if (card) setImage(await QRCode.toDataURL(card.code, { margin: 2, width: 240 }));
  }

  if (member.data?.is_removed) return null;
  return (
    <Card className="stack">
      <h2>{t("card.title")}</h2>
      <p className="muted">{t("card.body")}</p>
      <FormError error={error} />
      {image && member.data ? (
        <>
          <Banner tone="ok">{t("card.ready")}</Banner>
          <div className={`${styles.cardPreview} print-area`}>
            {member.data.photo_url && (
              // A signed, expiring link to the member's photo.
              // eslint-disable-next-line @next/next/no-img-element
              <img className={styles.cardPhoto} src={member.data.photo_url} alt="" />
            )}
            <strong>{member.data.name}</strong>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={image}
              width={240}
              height={240}
              alt={t("card.qr_alt", { name: member.data.name })}
            />
          </div>
          <div className="row">
            <Button variant="primary" onClick={() => window.print()}>
              {t("card.print")}
            </Button>
          </div>
        </>
      ) : (
        <div className="row">
          <Button
            variant="secondary"
            onClick={() => void issue()}
            disabled={isBusy || !member.data}
          >
            {t("card.make")}
          </Button>
        </div>
      )}
    </Card>
  );
}
