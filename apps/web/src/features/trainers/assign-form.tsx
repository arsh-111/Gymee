"use client";

import { useState } from "react";
import type { components } from "@gymee/api-client";
import { api, unwrap } from "@/lib/api";
import { todayIso } from "@/lib/dates";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { kgToGrams } from "@/lib/weights";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { CheckboxField, SelectField, TextField } from "@/components/ui/field";
import { Banner, FormError } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";
import { WEEKDAYS, weekdayLabel } from "./labels";
import styles from "./trainers.module.css";

type Exercise = components["schemas"]["ExerciseSummary"];
type ExerciseRow = {
  kind: "exercise";
  exercise: string;
  sets: string;
  amount: string;
  weight: string;
  weekday: string;
  note: string;
};
type TaskRow = { kind: "task"; title: string; due_on: string; note: string };
type Row = ExerciseRow | TaskRow;

// JavaScript counts Sunday as 0; the API counts Monday as 0, as Python does.
const todayWeekday = () => String((new Date().getDay() + 6) % 7);

const newExercise = (): ExerciseRow => ({
  kind: "exercise",
  exercise: "",
  sets: "3",
  amount: "",
  weight: "",
  weekday: todayWeekday(),
  note: "",
});
const newTask = (): TaskRow => ({ kind: "task", title: "", due_on: todayIso(), note: "" });

function toItem(row: Row, units: Map<string, Exercise["unit"]>) {
  const note = row.note.trim() || null;
  if (row.kind === "task")
    return { kind: "task" as const, title: row.title, due_on: row.due_on, note };
  const isSeconds = units.get(row.exercise) === "seconds";
  return {
    kind: "exercise" as const,
    exercise: row.exercise,
    sets: Number(row.sets),
    reps: isSeconds ? null : Number(row.amount),
    seconds: isSeconds ? Number(row.amount) : null,
    weight_g: kgToGrams(row.weight),
    weekday: Number(row.weekday),
    note,
  };
}

/** TRN-10, TRN-11, TRN-13: exercises from the reviewed library on a weekday, and other
 * tasks with a due date; the exercises can also be kept as a template. */
export function AssignForm({
  engagementId,
  name,
  onAssigned,
}: {
  engagementId: string;
  name: string;
  onAssigned: () => void;
}) {
  const library = useApi(async () => unwrap(await api.GET("/api/v1/exercises")), []);
  const [rows, setRows] = useState<Row[]>([newExercise()]);
  const [templateName, setTemplateName] = useState("");
  const [isSaving, setIsSaving] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const { isBusy, error, run } = useFormAction();
  const exercises = library.data ?? [];
  const units = new Map(exercises.map((e) => [e.slug, e.unit]));

  function change(index: number, patch: Partial<ExerciseRow> | Partial<TaskRow>) {
    setRows(rows.map((row, i) => (i === index ? ({ ...row, ...patch } as Row) : row)));
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    const done = await run(async () =>
      unwrap(
        await api.POST("/api/v1/engagements/{engagement_id}/assignments", {
          params: { path: { engagement_id: engagementId } },
          body: {
            items: rows.map((row) => toItem(row, units)),
            save_as: isSaving && templateName.trim() ? templateName.trim() : null,
          },
        }),
      ),
    );
    if (!done) return;
    setNotice(t("trainer.assigned", { name }));
    setRows([newExercise()]);
    setIsSaving(false);
    setTemplateName("");
    onAssigned();
  }

  const isComplete = rows.every((row) =>
    row.kind === "task" ? row.title.trim() && row.due_on : row.exercise && row.sets && row.amount,
  );

  return (
    <Card className="stack">
      <h2>{t("trainer.assign_title")}</h2>
      {notice && <Banner tone="ok">{notice}</Banner>}
      <FormError error={error} />
      <form className="stack" onSubmit={submit} noValidate>
        {rows.map((row, index) => (
          <fieldset key={index} className={styles.itemRow}>
            <legend className="visually-hidden">
              {row.kind === "task" ? t("trainer.task_title") : t("trainer.exercise")} {index + 1}
            </legend>
            {row.kind === "exercise" ? (
              <>
                <div className={styles.wide}>
                  <SelectField
                    label={t("trainer.exercise")}
                    value={row.exercise}
                    onChange={(e) => change(index, { exercise: e.target.value })}
                    options={[
                      { value: "", label: t("trainer.choose_exercise") },
                      ...exercises.map((e) => ({ value: e.slug, label: e.name })),
                    ]}
                  />
                </div>
                <TextField
                  label={t("trainer.sets")}
                  type="number"
                  min={1}
                  max={20}
                  inputMode="numeric"
                  value={row.sets}
                  onChange={(e) => change(index, { sets: e.target.value })}
                />
                <TextField
                  label={
                    units.get(row.exercise) === "seconds" ? t("trainer.seconds") : t("trainer.reps")
                  }
                  type="number"
                  min={1}
                  inputMode="numeric"
                  value={row.amount}
                  onChange={(e) => change(index, { amount: e.target.value })}
                />
                <TextField
                  label={t("trainer.weight")}
                  inputMode="decimal"
                  value={row.weight}
                  onChange={(e) => change(index, { weight: e.target.value })}
                />
                <SelectField
                  label={t("trainer.weekday")}
                  value={row.weekday}
                  onChange={(e) => change(index, { weekday: e.target.value })}
                  options={WEEKDAYS.map((d) => ({ value: String(d), label: weekdayLabel(d) }))}
                />
              </>
            ) : (
              <>
                <div className={styles.wide}>
                  <TextField
                    label={t("trainer.task_title")}
                    placeholder={t("trainer.task_placeholder")}
                    value={row.title}
                    onChange={(e) => change(index, { title: e.target.value })}
                  />
                </div>
                <TextField
                  label={t("trainer.due_on")}
                  type="date"
                  min={todayIso()}
                  value={row.due_on}
                  onChange={(e) => change(index, { due_on: e.target.value })}
                />
              </>
            )}
            <div className={styles.wide}>
              <TextField
                label={t("trainer.note")}
                value={row.note}
                onChange={(e) => change(index, { note: e.target.value })}
              />
            </div>
            <Button
              variant="ghost"
              onClick={() => setRows(rows.filter((_, i) => i !== index))}
              disabled={rows.length === 1}
            >
              {t("trainer.remove_row")}
            </Button>
          </fieldset>
        ))}
        <div className="row">
          <Button onClick={() => setRows([...rows, newExercise()])}>
            {t("trainer.add_exercise")}
          </Button>
          <Button onClick={() => setRows([...rows, newTask()])}>{t("trainer.add_task")}</Button>
        </div>
        <CheckboxField
          label={t("trainer.save_as")}
          checked={isSaving}
          onChange={(e) => setIsSaving(e.target.checked)}
        />
        {isSaving && (
          <TextField
            label={t("trainer.template_name")}
            value={templateName}
            onChange={(e) => setTemplateName(e.target.value)}
          />
        )}
        <div>
          <Button type="submit" variant="primary" disabled={isBusy || !isComplete}>
            {t("trainer.assign")}
          </Button>
        </div>
      </form>
    </Card>
  );
}
