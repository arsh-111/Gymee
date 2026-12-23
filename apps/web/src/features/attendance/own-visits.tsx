"use client";

import { api, unwrap } from "@/lib/api";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { Card } from "@/components/ui/card";
import { ProductivityDial } from "@/components/ui/productivity-dial";
import { StateView } from "@/components/ui/state-view";
import styles from "./attendance.module.css";

/** Monday-first weeks for one month, with null for days outside it. */
function monthGrid(monthIso: string): (string | null)[] {
  const [year, month] = monthIso.split("-").map(Number);
  const first = new Date(Date.UTC(year, month - 1, 1));
  const days = new Date(Date.UTC(year, month, 0)).getUTCDate();
  const lead = (first.getUTCDay() + 6) % 7;
  const cells: (string | null)[] = Array.from({ length: lead }, () => null);
  for (let day = 1; day <= days; day++) {
    cells.push(`${monthIso.slice(0, 8)}${String(day).padStart(2, "0")}`);
  }
  return cells;
}

/** The member's visits this month (APP-1), visits per week, streak and productivity rate
 * (APP-3, B9). */
export function OwnVisits({ version = 0 }: { version?: number }) {
  const visits = useApi(async () => unwrap(await api.GET("/api/v1/me/visits")), [version]);
  return (
    <StateView loadable={visits}>
      {(data) => {
        const visited = new Set(data.visit_days);
        const monthName = new Date(`${data.month}T00:00:00Z`).toLocaleDateString("en-IN", {
          month: "long",
          year: "numeric",
          timeZone: "UTC",
        });
        return (
          <Card>
            <div className="spread">
              <h2>{t("visits.this_month", { month: monthName })}</h2>
              <ProductivityDial percent={data.productivity.percent} />
            </div>
            <dl className={styles.figures}>
              <div>
                <dt>{t("visits.this_month_count")}</dt>
                <dd>{data.visits_this_month}</dd>
              </div>
              <div>
                <dt>{t("visits.per_week")}</dt>
                <dd>{data.weekly_average ?? t("visits.not_yet")}</dd>
              </div>
              <div>
                <dt>{t("visits.streak")}</dt>
                <dd>{t("visits.streak_weeks", { count: data.streak_weeks })}</dd>
              </div>
            </dl>
            <div className={styles.calendar} role="list" aria-label={t("visits.calendar")}>
              {monthGrid(data.month).map((day, index) =>
                day === null ? (
                  <span key={`blank-${index}`} aria-hidden="true" />
                ) : (
                  <span
                    key={day}
                    role="listitem"
                    className={visited.has(day) ? styles.visited : styles.day}
                    aria-label={`${Number(day.slice(8))} ${visited.has(day) ? t("visits.visited") : ""}`}
                  >
                    {Number(day.slice(8))}
                  </span>
                ),
              )}
            </div>
          </Card>
        );
      }}
    </StateView>
  );
}
