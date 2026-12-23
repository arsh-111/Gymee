"use client";

import { api, unwrap } from "@/lib/api";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { ButtonLink } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { useSession } from "@/features/session/use-session";
import { estimateMinutes, nextDayIndex } from "./schedule-math";
import { useWorkoutSync, WaitingWorkouts } from "./use-workout-sync";

/** Home (B6 "Home, no gym"): the next workout, this week's count, and workouts still
 * waiting on the phone. Once the five questions are answered and there is no schedule
 * yet, it points to the plan. */
export function TodayWorkout() {
  const { me } = useSession();
  const { waiting, discard } = useWorkoutSync(me.data?.user_id);
  const loaded = useApi(async () => {
    const [schedule, logs, profile] = await Promise.all([
      api.GET("/api/v1/training/schedule").then(unwrap),
      api.GET("/api/v1/training/logs").then(unwrap),
      api.GET("/api/v1/training/profile").then(unwrap),
    ]);
    return { schedule, lastDayName: logs[0]?.day_name ?? null, hasAnswers: profile !== null };
  }, []);
  const stats = useApi(async () => unwrap(await api.GET("/api/v1/training/stats")), []);
  if (!loaded.data) return null;
  const { schedule, lastDayName, hasAnswers } = loaded.data;
  if (!schedule) {
    if (!hasAnswers) return null;
    return (
      <Card className="stack">
        <h2>{t("today.no_plan_title")}</h2>
        <p className="muted">{t("today.no_plan_body")}</p>
        <div>
          <ButtonLink href="/plan" variant="primary">
            {t("today.get_plan")}
          </ButtonLink>
        </div>
      </Card>
    );
  }
  const index = nextDayIndex(schedule.days, lastDayName);
  const day = schedule.days[index];
  return (
    <Card className="stack">
      <WaitingWorkouts waiting={waiting} onDiscard={(id) => void discard(id)} />
      {day ? (
        <>
          <h2>{t("today.next", { name: day.name })}</h2>
          <p className="muted">
            {t("plan.day_summary", {
              count: day.items.length,
              minutes: estimateMinutes(day.items),
            })}
          </p>
          <div>
            <ButtonLink href={`/workout?day=${index}`} variant="primary">
              {t("plan.start")}
            </ButtonLink>
          </div>
        </>
      ) : (
        <p>{t("today.no_training_days")}</p>
      )}
      {stats.data && (
        <p>
          {t("today.this_week", { done: stats.data.week.done, planned: stats.data.week.planned })}
        </p>
      )}
    </Card>
  );
}
