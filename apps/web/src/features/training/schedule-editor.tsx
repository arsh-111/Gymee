"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import type { components } from "@gymee/api-client";
import { api, unwrap } from "@/lib/api";
import { bodyPartLabel } from "@/lib/exercise-labels";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { SelectField, TextField } from "@/components/ui/field";
import { PageHeader } from "@/components/ui/page-header";
import { FormError, StateView } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";
import { moveItem } from "./schedule-math";
import styles from "./training.module.css";

type Summary = components["schemas"]["ExerciseSummary"];
type Schedule = components["schemas"]["ScheduleOut"];
type EditItem = {
  exercise: string;
  sets: number;
  reps: number | null;
  seconds: number | null;
  rest_s: number;
};
type EditDay = { name: string; items: EditItem[] };

const MAX_DAYS = 7;
const MAX_ITEMS = 15;

function toEditDays(schedule: Schedule | null): EditDay[] {
  if (!schedule) return [{ name: t("plan.day_n", { n: 1 }), items: [] }];
  return schedule.days.map((day) => ({
    name: day.name,
    items: day.items.map(({ exercise, sets, reps, seconds, rest_s }) => ({
      exercise,
      sets,
      reps,
      seconds,
      rest_s,
    })),
  }));
}

function plannedFor(entry: Summary): EditItem {
  return entry.unit === "seconds"
    ? { exercise: entry.slug, sets: 3, reps: null, seconds: 30, rest_s: 45 }
    : { exercise: entry.slug, sets: 3, reps: 10, seconds: null, rest_s: 60 };
}

const wholeNumber = (text: string, low: number, high: number) =>
  Math.min(high, Math.max(low, Math.round(Number(text)) || low));

/** `/plan/edit` (USR-11): move days, swap an exercise for a similar one, add or remove
 * exercises, or build a schedule from nothing. Saving checks the version, so a change
 * made on another phone is never overwritten unseen. */
export function ScheduleEditor({ isNew }: { isNew: boolean }) {
  const loaded = useApi(async () => {
    const [schedule, library] = await Promise.all([
      api.GET("/api/v1/training/schedule").then(unwrap),
      api.GET("/api/v1/exercises").then(unwrap),
    ]);
    return { schedule: schedule ?? null, library };
  }, []);
  return (
    <StateView loadable={loaded}>
      {({ schedule, library }) => (
        <Editor
          key={schedule?.version ?? 0}
          initialName={isNew || !schedule ? t("plan.own_name") : schedule.name}
          initialDays={toEditDays(isNew ? null : schedule)}
          version={schedule?.version ?? 0}
          isOwn={isNew || !schedule}
          library={library}
          onStale={loaded.reload}
        />
      )}
    </StateView>
  );
}

function Editor({
  initialName,
  initialDays,
  version,
  isOwn,
  library,
  onStale,
}: {
  initialName: string;
  initialDays: EditDay[];
  version: number;
  isOwn: boolean;
  library: Summary[];
  onStale: () => void;
}) {
  const router = useRouter();
  const [name, setName] = useState(initialName);
  const [days, setDays] = useState(initialDays);
  const { isBusy, error, run } = useFormAction();
  const bySlug = new Map(library.map((entry) => [entry.slug, entry]));
  const sorted = [...library].sort(
    (a, b) => a.body_part.localeCompare(b.body_part) || a.name.localeCompare(b.name),
  );

  const changeDay = (index: number, change: (day: EditDay) => EditDay) =>
    setDays((current) => current.map((day, i) => (i === index ? change(day) : day)));
  const changeItem = (d: number, i: number, change: Partial<EditItem>) =>
    changeDay(d, (day) => ({
      ...day,
      items: day.items.map((item, at) => (at === i ? { ...item, ...change } : item)),
    }));

  function swapOptions(current: string) {
    const mine = bySlug.get(current);
    return sorted
      .filter(
        (e) =>
          !mine ||
          e.slug === current ||
          e.pattern === mine.pattern ||
          e.body_part === mine.body_part,
      )
      .map((e) => ({ value: e.slug, label: e.name }));
  }

  async function save() {
    const body = { name, days, version, is_own: isOwn };
    const saved = await run(async () =>
      unwrap(await api.PUT("/api/v1/training/schedule", { body })),
    );
    if (saved) router.push("/plan");
  }

  return (
    <>
      <PageHeader title={t("plan.edit_title")} subtitle={t("plan.edit_subtitle")} />
      <div className="stack">
        <TextField
          label={t("plan.schedule_name")}
          value={name}
          maxLength={60}
          onChange={(event) => setName(event.target.value)}
        />
        {days.map((day, d) => (
          <Card key={d} className={styles.dayEditor}>
            <TextField
              label={t("plan.day_name", { n: d + 1 })}
              value={day.name}
              maxLength={40}
              onChange={(event) => changeDay(d, (old) => ({ ...old, name: event.target.value }))}
            />
            {day.items.length === 0 && <p className="muted">{t("plan.rest_day")}</p>}
            {day.items.map((item, i) => {
              const entry = bySlug.get(item.exercise);
              const label = entry?.name ?? item.exercise;
              return (
                <div key={`${item.exercise}-${i}`} className={styles.itemEditor}>
                  <SelectField
                    label={t("plan.exercise_n", { n: i + 1 })}
                    value={item.exercise}
                    options={swapOptions(item.exercise)}
                    onChange={(event) => {
                      const next = bySlug.get(event.target.value);
                      if (next) changeItem(d, i, plannedFor(next));
                    }}
                  />
                  <TextField
                    label={t("plan.sets")}
                    type="number"
                    inputMode="numeric"
                    min={1}
                    max={10}
                    value={item.sets}
                    onChange={(event) =>
                      changeItem(d, i, { sets: wholeNumber(event.target.value, 1, 10) })
                    }
                  />
                  {item.seconds !== null ? (
                    <TextField
                      label={t("plan.seconds")}
                      type="number"
                      inputMode="numeric"
                      min={5}
                      max={600}
                      value={item.seconds}
                      onChange={(event) =>
                        changeItem(d, i, { seconds: wholeNumber(event.target.value, 5, 600) })
                      }
                    />
                  ) : (
                    <TextField
                      label={t("plan.reps")}
                      type="number"
                      inputMode="numeric"
                      min={1}
                      max={100}
                      value={item.reps ?? 10}
                      onChange={(event) =>
                        changeItem(d, i, { reps: wholeNumber(event.target.value, 1, 100) })
                      }
                    />
                  )}
                  <div className={styles.itemActions}>
                    <Button
                      variant="ghost"
                      disabled={i === 0}
                      aria-label={t("plan.move_up_named", { name: label })}
                      onClick={() =>
                        changeDay(d, (old) => ({ ...old, items: moveItem(old.items, i, -1) }))
                      }
                    >
                      {t("plan.move_up")}
                    </Button>
                    <Button
                      variant="ghost"
                      disabled={i === day.items.length - 1}
                      aria-label={t("plan.move_down_named", { name: label })}
                      onClick={() =>
                        changeDay(d, (old) => ({ ...old, items: moveItem(old.items, i, 1) }))
                      }
                    >
                      {t("plan.move_down")}
                    </Button>
                    <Button
                      variant="ghost"
                      aria-label={t("plan.remove_named", { name: label })}
                      onClick={() =>
                        changeDay(d, (old) => ({
                          ...old,
                          items: old.items.filter((_, at) => at !== i),
                        }))
                      }
                    >
                      {t("plan.remove")}
                    </Button>
                  </div>
                </div>
              );
            })}
            {day.items.length < MAX_ITEMS && (
              <SelectField
                label={t("plan.add_exercise")}
                value=""
                options={[
                  { value: "", label: t("plan.choose_exercise") },
                  ...sorted.map((e) => ({
                    value: e.slug,
                    label: `${bodyPartLabel(e.body_part)}: ${e.name}`,
                  })),
                ]}
                onChange={(event) => {
                  const entry = bySlug.get(event.target.value);
                  if (entry)
                    changeDay(d, (old) => ({ ...old, items: [...old.items, plannedFor(entry)] }));
                }}
              />
            )}
            <div className="row">
              <Button
                variant="ghost"
                disabled={d === 0}
                onClick={() => setDays((all) => moveItem(all, d, -1))}
              >
                {t("plan.day_earlier")}
              </Button>
              <Button
                variant="ghost"
                disabled={d === days.length - 1}
                onClick={() => setDays((all) => moveItem(all, d, 1))}
              >
                {t("plan.day_later")}
              </Button>
              <Button
                variant="ghost"
                disabled={days.length === 1}
                onClick={() => setDays((all) => all.filter((_, at) => at !== d))}
              >
                {t("plan.remove_day")}
              </Button>
            </div>
          </Card>
        ))}
        {days.length < MAX_DAYS && (
          <div>
            <Button
              onClick={() =>
                setDays((all) => [
                  ...all,
                  { name: t("plan.day_n", { n: all.length + 1 }), items: [] },
                ])
              }
            >
              {t("plan.add_day")}
            </Button>
          </div>
        )}
        <FormError error={error} />
        {error?.code === "stale" && (
          <div>
            <Button onClick={onStale}>{t("plan.reload")}</Button>
          </div>
        )}
        <div className="row">
          <Button variant="primary" disabled={isBusy} onClick={() => void save()}>
            {t("plan.save")}
          </Button>
          <Button variant="ghost" onClick={() => router.push("/plan")}>
            {t("common.cancel")}
          </Button>
        </div>
      </div>
    </>
  );
}
