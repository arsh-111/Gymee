import type { components } from "@gymee/api-client";
import { formatDate } from "@/lib/dates";
import { t } from "@/lib/i18n";
import { formatRupees } from "@/lib/money";
import { Card } from "@/components/ui/card";
import { StatusBadge } from "@/components/ui/status-badge";
import styles from "./billing.module.css";

export type PlanFacts = Pick<
  components["schemas"]["OwnFees"],
  "status" | "current_period" | "next_payment"
>;

export function daysLeftText({ current_period: period }: PlanFacts): string {
  if (!period) return t("fees.no_plan");
  if (!period.is_activated) return t("fees.starts_on_first_visit");
  if (period.days_left <= 0) return t("fees.ended_on", { date: formatDate(period.ends_on) });
  return t("fees.days_left", { count: period.days_left });
}

/** How much of the paid time is left, 0 to 100, or null when it has not started. */
function shareLeft({ current_period: period }: PlanFacts): number | null {
  if (!period?.is_activated) return null;
  const days = (Date.parse(period.ends_on) - Date.parse(period.starts_on)) / 86_400_000 + 1;
  return days > 0 ? Math.min(100, Math.max(0, (period.days_left / days) * 100)) : null;
}

/** The membership card (APP-2): plan, status, days left and what is owed next. Only draws
 * what it is given, so the public home page can show it. */
export function PlanCard({ facts, action }: { facts: PlanFacts; action?: React.ReactNode }) {
  const share = shareLeft(facts);
  return (
    <Card dark className={styles.plan}>
      <div className="spread">
        <h2 className={styles.planName}>{facts.current_period?.plan_name ?? t("fees.title")}</h2>
        <StatusBadge status={facts.status} />
      </div>
      <div>
        <p className={styles.daysLeft}>{daysLeftText(facts)}</p>
        {share !== null && (
          <span className={styles.track} aria-hidden="true">
            <span style={{ width: `${share}%` }} />
          </span>
        )}
      </div>
      {facts.next_payment && (
        <p className={styles.next}>
          {t("fees.next_payment_short", { amount: formatRupees(facts.next_payment.amount_paise) })}
        </p>
      )}
      {action}
    </Card>
  );
}

/** What is owed next and how to pay it (`children`). */
export function NextPaymentCard({
  next,
  children,
}: {
  next: Pick<components["schemas"]["PaymentQuote"], "amount_paise" | "plan_name" | "kind">;
  children?: React.ReactNode;
}) {
  return (
    <Card className="stack">
      <h2>{t("fees.next_payment")}</h2>
      <p>
        <strong className={styles.amount}>{formatRupees(next.amount_paise)}</strong>{" "}
        <span className="muted">· {next.plan_name}</span>
      </p>
      <p className="muted small">{t(`billing.kind_${next.kind}`)}</p>
      {children}
    </Card>
  );
}
