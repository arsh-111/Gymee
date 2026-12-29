"use client";

import type { components } from "@gymee/api-client";
import { api, unwrap } from "@/lib/api";
import { t } from "@/lib/i18n";
import { formatRupees } from "@/lib/money";
import { visitSite } from "@/lib/navigation";
import { isPhoneApp } from "@/lib/phone-app";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Banner, FormError } from "@/components/ui/state-view";
import { StatusBadge } from "@/components/ui/status-badge";
import { useFormAction } from "@/features/auth/use-form-action";

type Autopay = components["schemas"]["AutopayOut"];

/** PAY-6: hands the member to the gateway to pay what they owe. The server decides the
 * amount and counts the payment only on the gateway's signed confirmation. */
export function PayOnlineButton({
  amountPaise,
  onReturn,
}: {
  amountPaise: number;
  onReturn: () => void;
}) {
  const { isBusy, error, run } = useFormAction();
  async function pay() {
    await run(async () => {
      const link = unwrap(await api.POST("/api/v1/payment-links"));
      await visitSite(link.url, onReturn);
    });
  }
  return (
    <>
      <Button variant="primary" fullWidth disabled={isBusy} onClick={() => void pay()}>
        {t("fees.pay_online", { amount: formatRupees(amountPaise) })}
      </Button>
      <FormError error={error} />
    </>
  );
}

/** Back from the gateway (`?paid=1`): nothing shows as paid until the bank confirms. The
 * phone app is told only that the payment page was closed, which may be without paying. */
export function ConfirmingBanner({ onCheck }: { onCheck: () => void }) {
  return (
    <Banner tone="ok">
      {t(isPhoneApp ? "fees.confirming_if_paid" : "fees.confirming")}{" "}
      <button type="button" className="link-button" onClick={onCheck}>
        {t("fees.check_again")}
      </button>
    </Banner>
  );
}

function AutopayDetail({ autopay }: { autopay: Autopay | null }) {
  if (autopay?.status === "active" && autopay.needs_new_approval && autopay.fee_paise) {
    return (
      <Banner tone="warn">
        {t("autopay.new_fee", { amount: formatRupees(autopay.fee_paise) })}
      </Banner>
    );
  }
  if (autopay?.status === "active") {
    return <p>{t("autopay.on", { amount: formatRupees(autopay.amount_paise) })}</p>;
  }
  if (autopay?.status === "paused") return <p>{t("autopay.paused")}</p>;
  if (autopay?.status === "pending") return <p>{t("autopay.waiting")}</p>;
  return (
    <>
      <p className="muted">{t("autopay.about")}</p>
      {autopay?.status === "rejected" && <Banner tone="warn">{t("autopay.rejected")}</Banner>}
    </>
  );
}

/** PAY-7: the member turns UPI AutoPay on, approves it in their UPI app, and can turn
 * it off at any time. A new fee needs a new approval (Part A). */
export function AutopayCard({
  autopay,
  onChanged,
}: {
  autopay: Autopay | null;
  onChanged: () => void;
}) {
  const { isBusy, error, run } = useFormAction();
  const isOpen = autopay !== null && ["pending", "active", "paused"].includes(autopay.status);

  async function turnOn() {
    await run(async () => {
      const view = unwrap(await api.POST("/api/v1/mandates"));
      if (view.approval_url) await visitSite(view.approval_url, onChanged);
    });
  }
  async function turnOff(mandateId: string) {
    const view = await run(async () =>
      unwrap(
        await api.POST("/api/v1/mandates/{mandate_id}/cancel", {
          params: { path: { mandate_id: mandateId } },
        }),
      ),
    );
    if (view) onChanged();
  }

  return (
    <Card className="stack" aria-labelledby="autopay-title">
      <div className="spread">
        <h2 id="autopay-title">{t("autopay.title")}</h2>
        {autopay && isOpen && <StatusBadge status={autopay.status} />}
      </div>
      <AutopayDetail autopay={autopay} />
      <div className="row">
        {!isOpen && (
          <Button variant="primary" disabled={isBusy} onClick={() => void turnOn()}>
            {t("autopay.turn_on")}
          </Button>
        )}
        {autopay?.needs_new_approval && (
          <Button variant="primary" disabled={isBusy} onClick={() => void turnOn()}>
            {t("autopay.approve_new_fee")}
          </Button>
        )}
        {autopay?.status === "pending" && autopay.approval_url && (
          <Button
            variant="primary"
            onClick={() => void visitSite(autopay.approval_url as string, onChanged)}
          >
            {t("autopay.approve")}
          </Button>
        )}
        {autopay && isOpen && (
          <Button disabled={isBusy} onClick={() => void turnOff(autopay.id)}>
            {autopay.status === "pending" ? t("autopay.cancel_request") : t("autopay.turn_off")}
          </Button>
        )}
      </div>
      <FormError error={error} />
    </Card>
  );
}
