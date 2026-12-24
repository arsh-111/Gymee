"use client";

import Link from "next/link";
import { useState } from "react";
import { api, unwrap } from "@/lib/api";
import { t } from "@/lib/i18n";
import { formatRupees } from "@/lib/money";
import { useApi } from "@/lib/use-api";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { PageHeader } from "@/components/ui/page-header";
import { Banner, FormError, StateView } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";

type Outcome = "pay" | "expire" | "approve" | "reject" | "cancel" | "fail";

/** Development only: the fake gateway's page for a payment link, an AutoPay approval or
 * a debit. Each button acts as the member or their bank would; the fake then sends a
 * signed webhook, as Razorpay would, and the app counts the payment only from that. */
export function FakeCheckout({ recordId }: { recordId: string }) {
  const record = useApi(
    async () =>
      unwrap(
        await api.GET("/api/v1/dev/gateway/{record_id}", {
          params: { path: { record_id: recordId } },
        }),
      ),
    [recordId],
  );
  const { isBusy, error, run } = useFormAction();
  const [isDone, setIsDone] = useState(false);

  async function complete(outcome: Outcome) {
    const result = await run(async () =>
      unwrap(
        await api.POST("/api/v1/dev/gateway/{record_id}/complete", {
          params: { path: { record_id: recordId } },
          body: { outcome },
        }),
      ),
    );
    if (!result) return;
    if (result.next_url) {
      window.location.assign(result.next_url);
      return;
    }
    setIsDone(true);
    record.reload();
  }

  return (
    <main id="main" style={{ maxWidth: 520, margin: "0 auto", padding: 24 }}>
      <PageHeader title={t("dev.gateway_title")} subtitle={t("dev.gateway_subtitle")} />
      <StateView loadable={record}>
        {(found) => (
          <Card className="stack" aria-labelledby="gateway-record">
            <p className="muted small">{t(`dev.kind_${found.kind}`)}</p>
            <h2 id="gateway-record">{found.description}</h2>
            <p>
              <strong>{formatRupees(found.amount_paise)}</strong>
            </p>
            {found.max_amount_paise !== null && (
              <p className="small">
                {t("dev.max_amount", { amount: formatRupees(found.max_amount_paise) })}
              </p>
            )}
            <p className="muted small">{t("dev.gateway_status", { status: found.status })}</p>
            {isDone && <Banner tone="ok">{t("dev.done")}</Banner>}
            <div className="row">
              {found.outcomes.map((outcome) => (
                <Button
                  key={outcome}
                  variant={outcome === "pay" || outcome === "approve" ? "primary" : "secondary"}
                  disabled={isBusy}
                  onClick={() => void complete(outcome as Outcome)}
                >
                  {t(`dev.outcome_${outcome}`, { amount: formatRupees(found.amount_paise) })}
                </Button>
              ))}
            </div>
            <FormError error={error} />
            <Link href="/fees">{t("dev.back_to_fees")}</Link>
          </Card>
        )}
      </StateView>
    </main>
  );
}
