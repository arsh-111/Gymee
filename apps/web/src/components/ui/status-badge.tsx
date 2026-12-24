import { t } from "@/lib/i18n";
import styles from "./ui.module.css";

const TONE: Record<string, "ok" | "warn" | "bad" | "idle"> = {
  active: "ok",
  due_soon: "warn",
  pending_payment: "warn",
  frozen: "idle",
  expired: "bad",
  inactive: "idle",
  removed: "idle",
  sent: "ok",
  delivered: "ok",
  read: "ok",
  queued: "idle",
  failed: "bad",
  cancelled: "idle",
  paid_up: "ok",
  overdue: "bad",
  no_fee: "idle",
};

/** Status in words as well as colour (B7). */
export function StatusBadge({ status }: { status: string }) {
  return (
    <span className={`${styles.badge} ${styles[TONE[status] ?? "idle"]}`}>
      {t(`status.${status}`)}
    </span>
  );
}
