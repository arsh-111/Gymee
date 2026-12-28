"use client";

import { api, unwrap } from "@/lib/api";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { Card } from "@/components/ui/card";
import { StateView } from "@/components/ui/state-view";
import styles from "./dashboard.module.css";

const DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"] as const;
const STEPS = 5;

function hourLabel(hour: number): string {
  const suffix = hour < 12 ? "am" : "pm";
  return `${hour % 12 === 0 ? 12 : hour % 12} ${suffix}`;
}

/** Sequential, one hue (B7 primary), light to dark; no visits is the page ground. */
function step(count: number, max: number): number {
  return count === 0 || max === 0 ? 0 : Math.max(1, Math.ceil((count / max) * STEPS));
}

/** DSH-3: visits by weekday and hour, to show the busiest times. Owner only. */
export function BusyTimes() {
  const busy = useApi(async () => unwrap(await api.GET("/api/v1/dashboard/busy-times")), []);
  return (
    <Card className="stack">
      <h2>{t("dashboard.busy_title")}</h2>
      <StateView loadable={busy}>
        {(data) => {
          const max = Math.max(0, ...data.counts.flat());
          const used = data.counts.flatMap((row) =>
            row.flatMap((n, hour) => (n > 0 ? [hour] : [])),
          );
          // Show the hours that had visits, at least 6 am to 10 pm, so the grid stays readable.
          const first = Math.min(6, ...used);
          const last = Math.max(21, ...used);
          const hours = Array.from({ length: last - first + 1 }, (_, i) => first + i);
          if (max === 0) return <p className="muted">{t("dashboard.busy_empty")}</p>;
          return (
            <>
              <p className="muted">{t("dashboard.busy_subtitle", { weeks: data.weeks })}</p>
              {/* Focusable so the keyboard can scroll it on a phone; the table below reads it out. */}
              <div
                className={styles.heatWrap}
                tabIndex={0}
                role="region"
                aria-label={t("dashboard.busy_title")}
              >
                <div
                  className={styles.heat}
                  style={{
                    gridTemplateColumns: `3rem repeat(${hours.length}, minmax(1.5rem, 1fr))`,
                  }}
                  aria-hidden="true"
                >
                  <span />
                  {hours.map((hour) => (
                    <span key={hour} className={styles.hourLabel}>
                      {hour % 3 === 0 ? hourLabel(hour) : ""}
                    </span>
                  ))}
                  {DAYS.map((day, weekday) => (
                    <div key={day} className={styles.heatRow}>
                      <span className={styles.dayLabel}>{t(`days.${day}`)}</span>
                      {hours.map((hour) => {
                        const count = data.counts[weekday]![hour]!;
                        return (
                          <span
                            key={hour}
                            className={`${styles.cell} ${styles[`step${step(count, max)}`]}`}
                            title={t("dashboard.busy_cell", {
                              day: t(`days.${day}`),
                              hour: hourLabel(hour),
                              count,
                            })}
                          />
                        );
                      })}
                    </div>
                  ))}
                </div>
              </div>
              <div className={styles.legend} aria-hidden="true">
                <span>{t("dashboard.fewer")}</span>
                {Array.from({ length: STEPS + 1 }, (_, n) => (
                  <span key={n} className={`${styles.swatch} ${styles[`step${n}`]}`} />
                ))}
                <span>{t("dashboard.more")}</span>
              </div>
              <details>
                <summary>{t("dashboard.busy_table")}</summary>
                <div
                  className="table-wrap"
                  role="region"
                  aria-label={t("dashboard.busy_title")}
                  tabIndex={0}
                >
                  <table className="table">
                    <caption className="visually-hidden">{t("dashboard.busy_title")}</caption>
                    <thead>
                      <tr>
                        <th>{t("dashboard.hour")}</th>
                        {DAYS.map((day) => (
                          <th key={day}>{t(`days.${day}`)}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {hours.map((hour) => (
                        <tr key={hour}>
                          <th scope="row">{hourLabel(hour)}</th>
                          {DAYS.map((day, weekday) => (
                            <td key={day}>{data.counts[weekday]![hour]}</td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </details>
            </>
          );
        }}
      </StateView>
    </Card>
  );
}
