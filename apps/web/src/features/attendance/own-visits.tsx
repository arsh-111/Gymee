"use client";

import { api, unwrap } from "@/lib/api";
import { formatDate, formatDuration, formatTime } from "@/lib/dates";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ProductivityDial } from "@/components/ui/productivity-dial";
import { FormError, StateView } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";
import type { components } from "@gymee/api-client";
import styles from "./attendance.module.css";

type Visit = components["schemas"]["VisitOut"];

/** "10:00 am – 11:30 am · 1 h 30 min", or the arrival alone without a check-out. */
function visitTimes(visit: Visit): string {
  if (!visit.ended_at || visit.minutes === null) return formatTime(visit.started_at);
  return `${formatTime(visit.started_at)} – ${formatTime(visit.ended_at)} · ${formatDuration(visit.minutes)}`;
}

/** Proposed ATT-21, ATT-22: today's visit, with "Check out" while it is open. */
function TodayVisit({ visit, onChanged }: { visit: Visit; onChanged: () => void }) {
  const { isBusy, error, run } = useFormAction();
  async function checkOut() {
    const isSaved = await run(async () => {
      unwrap(
        await api.POST("/api/v1/visits/{visit_id}/check-out", {
          params: { path: { visit_id: visit.id } },
        }),
      );
      return true;
    });
    if (isSaved) onChanged();
  }
  return (
    <div className={styles.today}>
      {visit.ended_at && visit.minutes !== null ? (
        <p>
          <strong>{t("visits.today_done", { time: formatDuration(visit.minutes) })}</strong>
          <br />
          <span className="small">{visitTimes(visit)}</span>
        </p>
      ) : (
        <>
          <p>
            <strong>{t("visits.today_in", { time: formatTime(visit.started_at) })}</strong>
            <br />
            <span className="small">{t("visits.check_out_hint")}</span>
          </p>
          <Button disabled={isBusy} onClick={() => void checkOut()}>
            {t("visits.check_out")}
          </Button>
        </>
      )}
      <FormError error={error} />
    </div>
  );
}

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
 * (APP-3, B9), and time in the gym (proposed ATT-22); `detailed` lists the month's visits. */
export function OwnVisits({
  version = 0,
  detailed = false,
}: {
  version?: number;
  detailed?: boolean;
}) {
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
            {data.today?.is_counted && <TodayVisit visit={data.today} onChanged={visits.reload} />}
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
            <p className="small">
              {data.time.timed_visits === 0
                ? t("visits.time_none")
                : t("visits.time_month", {
                    total: formatDuration(data.time.total_minutes),
                    average: formatDuration(data.time.average_minutes ?? 0),
                    count: data.time.timed_visits,
                  })}
            </p>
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
            {detailed && data.visits.length > 0 && (
              <ul
                className={`stack ${styles.list} ${styles.timed}`}
                aria-label={t("visits.recent")}
              >
                {data.visits.map((v) => (
                  <li key={v.id} className="spread">
                    <span>{formatDate(v.visit_on)}</span>
                    <span className="muted">{visitTimes(v)}</span>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        );
      }}
    </StateView>
  );
}
