"use client";

import Link from "next/link";
import { useState } from "react";
import type { components } from "@gymee/api-client";
import { api, unwrap } from "@/lib/api";
import { todayIso } from "@/lib/dates";
import { setsText } from "@/lib/exercise-labels";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { Button, ButtonLink } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ExerciseStill } from "@/components/ui/exercise-swipe";
import { TextField } from "@/components/ui/field";
import { PageHeader } from "@/components/ui/page-header";
import { Banner, StateView } from "@/components/ui/state-view";
import { useSession } from "@/features/session/use-session";
import { gramsToKg, kgToGrams } from "@/lib/weights";
import { nextDayIndex } from "./schedule-math";
import { useWorkoutSync, WaitingWorkouts } from "./use-workout-sync";
import { queueWorkout, queuedWorkouts } from "./workout-outbox";
import styles from "./training.module.css";

type Item = components["schemas"]["ScheduleItemOut"];
type Day = components["schemas"]["ScheduleDayOut"];
type SetRow = { weight: string; count: string; isDone: boolean };

function startRows(item: Item): SetRow[] {
  const lastWeight = Math.max(0, ...item.last.map((set) => set.weight_g ?? 0));
  const weight = gramsToKg(item.next?.weight_g ?? lastWeight);
  const count = item.seconds
    ? (item.next?.seconds ?? item.seconds)
    : (item.next?.reps ?? item.reps ?? 10);
  return Array.from({ length: item.sets }, () => ({ weight, count: String(count), isDone: false }));
}

function lastTimeText(item: Item): string | null {
  if (!item.last.length) return null;
  const top = [...item.last].sort(
    (a, b) => (b.weight_g ?? 0) - (a.weight_g ?? 0) || (b.reps ?? 0) - (a.reps ?? 0),
  )[0];
  const value = item.seconds
    ? t("workout.seconds_value", { seconds: top.seconds ?? 0 })
    : top.weight_g
      ? t("workout.weight_reps", { kg: gramsToKg(top.weight_g), reps: top.reps ?? 0 })
      : t("workout.reps_value", { reps: top.reps ?? 0 });
  return t("workout.last_time", { value });
}

const wholeOrNull = (text: string) => {
  const value = Math.round(Number(text));
  return Number.isFinite(value) && value >= 0 && text.trim() !== "" ? value : null;
};

/** `/workout` (USR-12): log sets, repetitions and weight in a few taps. The finished
 * workout is saved on the phone first and sent when there is internet. */
export function WorkoutLogger({ dayParam }: { dayParam: string | null }) {
  const loaded = useApi(async () => {
    const [schedule, logs] = await Promise.all([
      api.GET("/api/v1/training/schedule").then(unwrap),
      api.GET("/api/v1/training/logs").then(unwrap),
    ]);
    return { schedule, lastDayName: logs[0]?.day_name ?? null };
  }, []);
  return (
    <StateView loadable={loaded}>
      {({ schedule, lastDayName }) => {
        if (!schedule) {
          return (
            <>
              <PageHeader title={t("workout.title")} />
              <Card className="stack">
                <p>{t("workout.no_schedule")}</p>
                <div>
                  <ButtonLink href="/plan" variant="primary">
                    {t("workout.get_plan")}
                  </ButtonLink>
                </div>
              </Card>
            </>
          );
        }
        const asked = dayParam === null ? Number.NaN : Number(dayParam);
        const index = schedule.days[asked]?.items.length
          ? asked
          : nextDayIndex(schedule.days, lastDayName);
        const day = schedule.days[index];
        if (!day) return <p className="muted">{t("plan.rest_day")}</p>;
        return <DayLog key={index} day={day} />;
      }}
    </StateView>
  );
}

function DayLog({ day }: { day: Day }) {
  const { me } = useSession();
  const userId = me.data?.user_id;
  const { waiting, sync, discard } = useWorkoutSync(userId);
  const [blocks, setBlocks] = useState(() =>
    day.items.map((item) => ({ item, rows: startRows(item) })),
  );
  const [problem, setProblem] = useState("");
  const [result, setResult] = useState<"sent" | "waiting" | null>(null);

  const changeRow = (b: number, r: number, change: Partial<SetRow>) =>
    setBlocks((all) =>
      all.map((block, i) =>
        i === b
          ? {
              ...block,
              rows: block.rows.map((row, at) => (at === r ? { ...row, ...change } : row)),
            }
          : block,
      ),
    );

  async function finish() {
    const sets = blocks.flatMap(({ item, rows }) =>
      rows
        .filter((row) => row.isDone)
        .map((row) => ({
          exercise: item.exercise,
          reps: item.seconds ? null : wholeOrNull(row.count),
          seconds: item.seconds ? wholeOrNull(row.count) : null,
          weight_g: kgToGrams(row.weight),
        })),
    );
    if (!sets.length) {
      setProblem(t("workout.tick_one"));
      return;
    }
    if (!userId) return;
    const id = crypto.randomUUID();
    await queueWorkout({
      id,
      user_id: userId,
      queued_ms: Date.now(),
      body: {
        performed_on: todayIso(),
        day_name: day.name,
        sets,
        finished_at: new Date().toISOString(),
      },
    });
    await sync();
    const stillHere = (await queuedWorkouts(userId)).some((entry) => entry.id === id);
    setResult(stillHere ? "waiting" : "sent");
  }

  if (result) {
    return (
      <>
        <PageHeader title={t("workout.finished_title")} />
        <Card className="stack">
          <Banner tone={result === "sent" ? "ok" : "warn"}>
            {result === "sent" ? t("workout.saved") : t("workout.saved_offline")}
          </Banner>
          <div className="row">
            <ButtonLink href="/progress" variant="primary">
              {t("workout.see_progress")}
            </ButtonLink>
            <ButtonLink href="/plan">{t("workout.back_to_plan")}</ButtonLink>
          </div>
        </Card>
      </>
    );
  }

  return (
    <>
      <PageHeader title={day.name} subtitle={t("workout.subtitle")} />
      <div className="stack">
        <WaitingWorkouts waiting={waiting} onDiscard={(id) => void discard(id)} />
        {blocks.map(({ item, rows }, b) => (
          <Card key={`${item.exercise}-${b}`} className="stack">
            <div className={styles.itemHead}>
              <ExerciseStill slug={item.exercise} className={styles.itemStill} />
              <h2>{item.name}</h2>
              <Link href={`/exercises/view?slug=${item.exercise}`}>{t("workout.show_me")}</Link>
            </div>
            <p className="muted small">
              {setsText(item)}
              {lastTimeText(item) && ` · ${lastTimeText(item)}`}
            </p>
            {rows.map((row, r) => (
              <div key={r} className={styles.setRow}>
                <span className={styles.setLabel}>{t("workout.set_n", { n: r + 1 })}</span>
                <TextField
                  label={t("workout.kg")}
                  inputMode="decimal"
                  value={row.weight}
                  onChange={(event) => changeRow(b, r, { weight: event.target.value })}
                />
                <TextField
                  label={item.seconds ? t("workout.seconds") : t("workout.reps")}
                  inputMode="numeric"
                  value={row.count}
                  onChange={(event) => changeRow(b, r, { count: event.target.value })}
                />
                <button
                  type="button"
                  className={styles.setDone}
                  aria-pressed={row.isDone}
                  aria-label={t("workout.done_named", { name: item.name, n: r + 1 })}
                  onClick={() => changeRow(b, r, { isDone: !row.isDone })}
                >
                  ✓
                </button>
              </div>
            ))}
            <div>
              <Button
                variant="ghost"
                onClick={() =>
                  setBlocks((all) =>
                    all.map((block, i) =>
                      i === b
                        ? {
                            ...block,
                            rows: [
                              ...block.rows,
                              { weight: "", count: "", ...block.rows.at(-1), isDone: false },
                            ],
                          }
                        : block,
                    ),
                  )
                }
              >
                {t("workout.add_set")}
              </Button>
            </div>
          </Card>
        ))}
        {problem && <Banner tone="bad">{problem}</Banner>}
        <Button variant="primary" fullWidth onClick={() => void finish()}>
          {t("workout.finish")}
        </Button>
      </div>
    </>
  );
}
