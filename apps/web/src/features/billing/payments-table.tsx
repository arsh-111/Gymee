import type { components } from "@gymee/api-client";
import { formatDate } from "@/lib/dates";
import { t } from "@/lib/i18n";
import { formatRupees } from "@/lib/money";
import { StatusBadge } from "@/components/ui/status-badge";

export type OwnPayment = components["schemas"]["OwnPayment"];

/** A member's own payments (APP-2). `receipt` draws the receipt cell, so this only draws
 * what it is given and the public home page can show it. */
export function PaymentsTable({
  payments,
  receipt,
}: {
  payments: OwnPayment[];
  receipt: (payment: OwnPayment) => React.ReactNode;
}) {
  return (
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
          {payments.map((payment) => (
            <tr key={payment.id}>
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
              <td>{receipt(payment)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
