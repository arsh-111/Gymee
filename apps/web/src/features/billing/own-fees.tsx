"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import type { components } from "@gymee/api-client";
import { api, unwrap } from "@/lib/api";
import { formatDate } from "@/lib/dates";
import { t } from "@/lib/i18n";
import { formatRupees } from "@/lib/money";
import { useApi } from "@/lib/use-api";
import { Card } from "@/components/ui/card";
import { PageHeader } from "@/components/ui/page-header";
import { FormError, StateView } from "@/components/ui/state-view";
import { StatusBadge } from "@/components/ui/status-badge";
import { useFormAction } from "@/features/auth/use-form-action";
import { AutopayCard, ConfirmingBanner, PayOnlineButton } from "./online-payment";
import { openReceipt } from "./open-receipt";

type OwnFees = components["schemas"]["OwnFees"];
type OwnPayment = components["schemas"]["OwnPayment"];

function useOwnFees() {
  return useApi(async () => unwrap(await api.GET("/api/v1/me/fees")), []);
}

function daysLeftText(fees: OwnFees): string {
  const period = fees.current_period;
  if (!period) return t("fees.no_plan");
  if (!period.is_activated) return t("fees.starts_on_first_visit");
  if (period.days_left <= 0) return t("fees.ended_on", { date: formatDate(period.ends_on) });
  return t("fees.days_left", { count: period.days_left });
}

/** Member home (APP-2): plan status and days left, linking to the fees page. */
export function PlanSummary() {
  const fees = useOwnFees();
  return (
    <StateView loadable={fees}>
      {(data) => (
        <Card>
          <div className="spread">
            <div>
              <h2>{data.current_period?.plan_name ?? t("fees.title")}</h2>
              <p className="muted">{daysLeftText(data)}</p>
            </div>
            <StatusBadge status={data.status} />
          </div>
          {data.next_payment && (
            <p>
              {t("fees.next_payment_short", {
                amount: formatRupees(data.next_payment.amount_paise),
              })}
            </p>
          )}
          <Link href="/fees">{t("fees.see_fees")}</Link>
        </Card>
      )}
    </StateView>
  );
}

function PaymentRow({ payment }: { payment: OwnPayment }) {
  const { error, run } = useFormAction();
  return (
    <tr>
      <td>
        {formatDate(payment.paid_on)}
        <span className="muted small"> · {t(`billing.method_${payment.method}`)}</span>
      </td>
      <td>
        {formatRupees(payment.amount_paise)}
        {payment.status !== "confirmed" && (
          <>
            {" "}
            <StatusBadge status={payment.status} />
          </>
        )}
        {payment.refunded_paise > 0 && (
          <span className="muted small">
            {" "}
            · {t("fees.refunded", { amount: formatRupees(payment.refunded_paise) })}
          </span>
        )}
      </td>
      <td>
        {payment.invoice_id && (
          <button
            type="button"
            className="link-button"
            onClick={() =>
              void run(() => openReceipt(payment.invoice_id as string, { isOwn: true }))
            }
          >
            {payment.receipt_number}
          </button>
        )}
        <FormError error={error} />
      </td>
    </tr>
  );
}

/** `/fees` (APP-2): plan, status, days left, what is owed next, and every payment with
 * its receipt. Where the gym takes them, paying online (PAY-6) and UPI AutoPay (PAY-7). */
export function OwnFeesScreen() {
  const fees = useOwnFees();
  // The gateway sends the member back here; the payment counts once the bank confirms.
  const isBackFromGateway = useSearchParams().has("paid");
  return (
    <>
      <PageHeader title={t("fees.title")} />
      {isBackFromGateway && <ConfirmingBanner onCheck={fees.reload} />}
      <StateView loadable={fees}>
        {(data) => (
          <div className="stack">
            <Card className="stack">
              <div className="spread">
                <h2>{data.current_period?.plan_name ?? t("fees.no_plan")}</h2>
                <StatusBadge status={data.status} />
              </div>
              <p>{daysLeftText(data)}</p>
              {data.current_period && (
                <p className="muted small">
                  {t("fees.period", {
                    from: formatDate(data.current_period.starts_on),
                    to: formatDate(data.current_period.ends_on),
                  })}
                </p>
              )}
            </Card>
            {data.next_payment && (
              <Card className="stack">
                <h2>{t("fees.next_payment")}</h2>
                <p>
                  <strong>{formatRupees(data.next_payment.amount_paise)}</strong>{" "}
                  <span className="muted">· {data.next_payment.plan_name}</span>
                </p>
                <p className="muted small">{t(`billing.kind_${data.next_payment.kind}`)}</p>
                {data.can_pay_online ? (
                  <>
                    <PayOnlineButton amountPaise={data.next_payment.amount_paise} />
                    <p className="muted small">{t("fees.or_at_desk")}</p>
                  </>
                ) : (
                  <p className="small">{t("fees.pay_at_desk")}</p>
                )}
              </Card>
            )}
            {data.can_use_autopay && <AutopayCard autopay={data.autopay} onChanged={fees.reload} />}
            <Card className="stack">
              <h2>{t("fees.payments")}</h2>
              {data.payments.length === 0 ? (
                <p className="muted">{t("fees.no_payments")}</p>
              ) : (
                <div className="table-wrap">
                  <table className="table">
                    <thead>
                      <tr>
                        <th>{t("fees.paid_on")}</th>
                        <th>{t("fees.amount")}</th>
                        <th>{t("billing.receipt")}</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.payments.map((payment) => (
                        <PaymentRow key={payment.id} payment={payment} />
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </Card>
          </div>
        )}
      </StateView>
    </>
  );
}
