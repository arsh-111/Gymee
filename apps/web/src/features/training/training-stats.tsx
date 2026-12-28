"use client";

import { api, unwrap } from "@/lib/api";
import { muscleLabel } from "@/lib/exercise-labels";
import { formatDate } from "@/lib/dates";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { Card, Stat } from "@/components/ui/card";
import { StateView } from "@/components/ui/state-view";
import { gramsToKg } from "@/lib/weights";
import styles from "./training.module.css";

type SetNumbers = { weight_g: number; reps: number; seconds: number };

function topSetText(set: SetNumbers): string {
  if (set.seconds) return t("workout.seconds_value", { seconds: set.seconds });
  return set.weight_g
    ? t("workout.weight_reps", { kg: gramsToKg(set.weight_g), reps: set.reps })
    : t("workout.reps_value", { reps: set.reps });
}

/** USR-13 (Part A "Training stats"): workouts done of planned, streak, training days
 * per muscle group this week, and progress on each exercise. */
export function TrainingStats() {
  const stats = useApi(async () => unwrap(await api.GET("/api/v1/training/stats")), []);
  return (
    <Card className="stack">
      <h2>{t("stats.title")}</h2>
      <StateView loadable={stats}>
        {(data) => {
          const muscles = Object.entries(data.muscle_days);
          return (
            <>
              <div className="grid-tight">
                <Stat
                  value={`${data.week.done} / ${data.week.planned}`}
                  label={t("stats.this_week")}
                />
                <Stat
                  value={`${data.month.done} / ${data.month.planned}`}
                  label={t("stats.this_month")}
                />
                <Stat value={data.streak_weeks} label={t("stats.streak")} />
              </div>
              <h3>{t("stats.muscle_days")}</h3>
              {muscles.length === 0 ? (
                <p className="muted">{t("stats.no_workouts_week")}</p>
              ) : (
                <ul className={styles.bars}>
                  {muscles.map(([muscle, days]) => (
                    <li key={muscle} className={styles.bar}>
                      <span>{muscleLabel(muscle)}</span>
                      <span className={styles.barTrack} aria-hidden="true">
                        <span
                          className={styles.barFill}
                          style={{ width: `${(days / 7) * 100}%` }}
                        />
                      </span>
                      <span>{t("stats.days_value", { days })}</span>
                    </li>
                  ))}
                </ul>
              )}
              <h3>{t("stats.exercises")}</h3>
              {data.exercises.length === 0 ? (
                <p className="muted">{t("stats.no_workouts")}</p>
              ) : (
                <div
                  className="table-wrap"
                  role="region"
                  aria-label={t("stats.exercises")}
                  tabIndex={0}
                >
                  <table className="table">
                    <thead>
                      <tr>
                        <th scope="col">{t("stats.exercise")}</th>
                        <th scope="col">{t("stats.sessions")}</th>
                        <th scope="col">{t("stats.best")}</th>
                        <th scope="col">{t("stats.latest")}</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.exercises.map((entry) => (
                        <tr key={entry.exercise}>
                          <td>{entry.name}</td>
                          <td>{entry.sessions}</td>
                          <td>{topSetText(entry.best)}</td>
                          <td>
                            {topSetText(entry.latest)}{" "}
                            <span className="muted small">{formatDate(entry.last_on)}</span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </>
          );
        }}
      </StateView>
    </Card>
  );
}
