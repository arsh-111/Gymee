"use client";

import { useState } from "react";
import { api, unwrap } from "@/lib/api";
import { formatDateTime } from "@/lib/dates";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { TextField } from "@/components/ui/field";
import { Banner, FormError, StateView } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";
import { useSession } from "@/features/session/use-session";

/** ATT-7: link an RFID card to a member. Staff tap the card on a USB reader, which types
 * the number into the box. Only a hash is kept; a new card replaces the old one. */
export function RfidCard({ memberId }: { memberId: string }) {
  const isOn = useSession().activeGym?.features.rfid ?? false;
  const path = { params: { path: { member_id: memberId } } };
  const card = useApi(
    async () =>
      isOn ? unwrap(await api.GET("/api/v1/members/{member_id}/rfid-card", path)) : null,
    [memberId, isOn],
  );
  const [number, setNumber] = useState("");
  const [notice, setNotice] = useState<string | null>(null);
  const { isBusy, error, run } = useFormAction();

  async function link(event: React.FormEvent) {
    event.preventDefault();
    const linked = await run(async () =>
      unwrap(
        await api.PUT("/api/v1/members/{member_id}/rfid-card", {
          ...path,
          body: { number: number.trim() },
        }),
      ),
    );
    if (linked) {
      setNumber("");
      setNotice(t("rfid.linked"));
      card.reload();
    }
  }

  async function unlink() {
    if (!window.confirm(t("rfid.confirm_unlink"))) return;
    const done = await run(async () =>
      unwrap(await api.POST("/api/v1/members/{member_id}/rfid-card/cancel", path)),
    );
    if (done) {
      setNotice(t("rfid.unlinked"));
      card.reload();
    }
  }

  if (!isOn) return null;
  return (
    <Card className="stack">
      <h2>{t("rfid.title")}</h2>
      {notice && <Banner tone="ok">{notice}</Banner>}
      <FormError error={error} />
      <StateView loadable={card}>
        {(data) => (
          <>
            {data?.is_linked && data.linked_at ? (
              <div className="spread">
                <p>{t("rfid.is_linked", { when: formatDateTime(data.linked_at) })}</p>
                <Button variant="ghost" onClick={() => void unlink()} disabled={isBusy}>
                  {t("rfid.unlink")}
                </Button>
              </div>
            ) : (
              <p className="muted">{t("rfid.none")}</p>
            )}
            <form className="grid-2" onSubmit={link} noValidate>
              <TextField
                label={data?.is_linked ? t("rfid.replace") : t("rfid.number")}
                hint={t("rfid.hint")}
                autoComplete="off"
                value={number}
                onChange={(e) => setNumber(e.target.value)}
              />
              <div>
                <Button type="submit" variant="primary" disabled={isBusy || !number.trim()}>
                  {t("rfid.link")}
                </Button>
              </div>
            </form>
          </>
        )}
      </StateView>
    </Card>
  );
}
