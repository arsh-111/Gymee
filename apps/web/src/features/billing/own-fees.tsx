"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { api, unwrap } from "@/lib/api";
import { formatDate } from "@/lib/dates";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { Card } from "@/components/ui/card";
import { PageHeader } from "@/components/ui/page-header";
import { FormError, StateView } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";
import { AutopayCard, ConfirmingBanner, PayOnlineButton } from "./online-payment";
import { openReceipt } from "./open-receipt";
import { PaymentsTable, type OwnPayment } from "./payments-table";
import { NextPaymentCard, PlanCard } from "./plan-card";

function useOwnFees() {
  return useApi(async () => unwrap(await api.GET("/api/v1/me/fees")), []);
}

/** Member home (APP-2): plan status and days left, linking to the fees page. */
export function PlanSummary() {
  const fees = useOwnFees();
  return (
    <StateView loadable={fees}>
      {(data) => <PlanCard facts={data} action={<Link href="/fees">{t("fees.see_fees")}</Link>} />}
    </StateView>
  );
}

function ReceiptButton({ payment }: { payment: OwnPayment }) {
  const { error, run } = useFormAction();
  return (
    <>
      {payment.invoice_id && (
        <button
          type="button"
          className="link-button"
          onClick={() => void run(() => openReceipt(payment, { isOwn: true }))}
        >
          {payment.receipt_number}
        </button>
      )}
      <FormError error={error} />
    </>
  );
}

/** `/fees` (APP-2): plan, status, days left, what is owed next, and every payment with
 * its receipt. Where the gym takes them, paying online (PAY-6) and UPI AutoPay (PAY-7). */
export function OwnFeesScreen() {
  const fees = useOwnFees();
  // The gateway sends the member back here; the payment counts once the bank confirms.
  const isBackFromGateway = useSearchParams().has("paid");
  const router = useRouter();

  function returnFromGateway() {
    router.replace("/fees?paid=1");
    fees.reload();
  }

  return (
    <>
      <PageHeader title={t("fees.title")} />
      {isBackFromGateway && <ConfirmingBanner onCheck={fees.reload} />}
      <StateView loadable={fees}>
        {(data) => (
          <div className="stack">
            <PlanCard
              facts={{ ...data, next_payment: null }}
              action={
                data.current_period && (
                  <p className="small" style={{ margin: 0 }}>
                    {t("fees.period", {
                      from: formatDate(data.current_period.starts_on),
                      to: formatDate(data.current_period.ends_on),
                    })}
                  </p>
                )
              }
            />
            {data.next_payment && (
              <NextPaymentCard next={data.next_payment}>
                {data.can_pay_online ? (
                  <>
                    <PayOnlineButton
                      amountPaise={data.next_payment.amount_paise}
                      onReturn={returnFromGateway}
                    />
                    <p className="muted small">{t("fees.or_at_desk")}</p>
                  </>
                ) : (
                  <p className="small">{t("fees.pay_at_desk")}</p>
                )}
              </NextPaymentCard>
            )}
            {data.can_use_autopay && <AutopayCard autopay={data.autopay} onChanged={fees.reload} />}
            <Card className="stack">
              <h2>{t("fees.payments")}</h2>
              {data.payments.length === 0 ? (
                <p className="muted">{t("fees.no_payments")}</p>
              ) : (
                <PaymentsTable
                  payments={data.payments}
                  receipt={(payment) => <ReceiptButton payment={payment} />}
                />
              )}
            </Card>
          </div>
        )}
      </StateView>
    </>
  );
}
