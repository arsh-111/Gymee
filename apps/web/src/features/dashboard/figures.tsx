import type { components } from "@gymee/api-client";
import { t } from "@/lib/i18n";
import { formatRupees } from "@/lib/money";
import styles from "./dashboard.module.css";

export type DayFigures = Pick<
  components["schemas"]["Dashboard"],
  | "active_members"
  | "collected_this_month_paise"
  | "collected_today_paise"
  | "due_members"
  | "due_soon_days"
  | "due_amount_paise"
  | "overdue_paise"
  | "overdue_members"
  | "visits_today"
>;

function Tile({ figure, label, detail }: { figure: string; label: string; detail?: string }) {
  return (
    <div className={styles.tile}>
      <span className={styles.label}>{label}</span>
      <span className={styles.figure}>{figure}</span>
      {detail && <span className="small muted">{detail}</span>}
    </div>
  );
}

/** DSH-1: the day's figures. The front desk sees today's collection in place of money.
 * Only draws what it is given, so the public page for gyms can show it. */
export function Figures({ data }: { data: DayFigures }) {
  const isOwner = data.collected_this_month_paise !== null;
  return (
    <section className={styles.tiles} aria-label={t("dashboard.figures")}>
      <Tile figure={String(data.active_members)} label={t("dashboard.active")} />
      {isOwner ? (
        <Tile
          figure={formatRupees(data.collected_this_month_paise ?? 0)}
          label={t("dashboard.collected_month")}
          detail={t("dashboard.collected_today", {
            amount: formatRupees(data.collected_today_paise),
          })}
        />
      ) : (
        <Tile
          figure={formatRupees(data.collected_today_paise)}
          label={t("dashboard.collected_today_label")}
        />
      )}
      <Tile
        figure={String(data.due_members)}
        label={t("dashboard.due", { days: data.due_soon_days })}
        detail={data.due_amount_paise !== null ? formatRupees(data.due_amount_paise) : undefined}
      />
      <Tile
        figure={
          data.overdue_paise !== null
            ? formatRupees(data.overdue_paise)
            : String(data.overdue_members)
        }
        label={t("dashboard.overdue")}
        detail={
          data.overdue_paise !== null
            ? t("dashboard.overdue_members", { count: data.overdue_members })
            : undefined
        }
      />
      <Tile figure={String(data.visits_today)} label={t("dashboard.visits_today")} />
    </section>
  );
}
