"use client";

import Link from "next/link";
import { useState } from "react";
import type { components } from "@gymee/api-client";
import { api, unwrap } from "@/lib/api";
import { setsText } from "@/lib/exercise-labels";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { Button, ButtonLink } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ExerciseStill } from "@/components/ui/exercise-swipe";
import { PageHeader } from "@/components/ui/page-header";
import { Banner, FormError, StateView } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";
import { gramsToKg } from "@/lib/weights";
import { estimateMinutes, nextDayIndex } from "./schedule-math";
import styles from "./training.module.css";

export type Schedule = components["schemas"]["ScheduleOut"];
type Item = components["schemas"]["ScheduleItemOut"];

/** `/plan` (USR-10, USR-11, APP-7): the weekly schedule, or the ways to get one. */
/** `first` (a trainer's assignments, APP-5) comes from the route and shows before the
 * person's own schedule, as Part A asks. */
export function PlanScreen({ first }: { first?: React.ReactNode }) {
  const schedule = useApi(async () => unwrap(await api.GET("/api/v1/training/schedule")), []);
  const logs = useApi(async () => unwrap(await api.GET("/api/v1/training/logs")), []);
  const [isChoosing, setIsChoosing] = useState(false);
  return (
    <StateView loadable={schedule}>
      {(data) =>
        data && !isChoosing ? (
          <ScheduleView
            first={first}
            schedule={data}
            nextDay={nextDayIndex(data.days, logs.data?.[0]?.day_name)}
            onChange={() => setIsChoosing(true)}
          />
        ) : (
          <ChoosePlan
            first={first}
            hasSchedule={Boolean(data)}
            onChosen={() => {
              setIsChoosing(false);
              schedule.reload();
            }}
            onCancel={data ? () => setIsChoosing(false) : undefined}
          />
        )
      }
    </StateView>
  );
}

function nextText(item: Item): string | null {
  if (!item.next) return null;
  if (item.next.weight_g) return t("plan.next_weight", { kg: gramsToKg(item.next.weight_g) });
  if (item.next.reps) return t("plan.next_reps", { reps: item.next.reps });
  if (item.next.seconds) return t("plan.next_seconds", { seconds: item.next.seconds });
  return null;
}

function ScheduleView({
  first,
  schedule,
  nextDay,
  onChange,
}: {
  first?: React.ReactNode;
  schedule: Schedule;
  nextDay: number;
  onChange: () => void;
}) {
  return (
    <>
      <PageHeader
        title={schedule.name}
        subtitle={t(`plan.source_${schedule.source}`)}
        action={<ButtonLink href="/plan/edit">{t("plan.edit")}</ButtonLink>}
      />
      <div className="stack">
        {first}
        {schedule.easier_week && <Banner tone="warn">{t("plan.easier_week")}</Banner>}
        {schedule.days.map((day, index) => (
          <Card key={`${day.name}-${index}`} className="stack">
            <div className="spread">
              <h2>
                {day.name}
                {index === nextDay && <span className={styles.nextTag}>{t("plan.next_tag")}</span>}
              </h2>
              {day.items.length > 0 && (
                <span className="muted small">
                  {t("plan.day_summary", {
                    count: day.items.length,
                    minutes: estimateMinutes(day.items),
                  })}
                </span>
              )}
            </div>
            {day.items.length === 0 ? (
              <p className="muted">{t("plan.rest_day")}</p>
            ) : (
              <ul className={styles.items}>
                {day.items.map((item, position) => (
                  <li key={`${item.exercise}-${position}`} className={styles.item}>
                    <ExerciseStill slug={item.exercise} className={styles.itemStill} />
                    <span className={styles.itemText}>
                      <Link href={`/exercises/view?slug=${item.exercise}`}>{item.name}</Link>
                      <span className="muted small">{setsText(item)}</span>
                    </span>
                    {nextText(item) && <span className={styles.hint}>{nextText(item)}</span>}
                  </li>
                ))}
              </ul>
            )}
            {day.items.length > 0 && (
              <div>
                <ButtonLink
                  href={`/workout?day=${index}`}
                  variant={index === nextDay ? "primary" : "secondary"}
                >
                  {t("plan.start")}
                </ButtonLink>
              </div>
            )}
          </Card>
        ))}
        <div>
          <Button variant="ghost" onClick={onChange}>
            {t("plan.change")}
          </Button>
        </div>
      </div>
    </>
  );
}

function ChoosePlan({
  first,
  hasSchedule,
  onChosen,
  onCancel,
}: {
  first?: React.ReactNode;
  hasSchedule: boolean;
  onChosen: () => void;
  onCancel?: () => void;
}) {
  const templates = useApi(async () => unwrap(await api.GET("/api/v1/training/templates")), []);
  const { isBusy, error, run } = useFormAction();

  async function suggest() {
    const saved = await run(async () =>
      unwrap(await api.POST("/api/v1/training/schedule/suggest")),
    );
    if (saved) onChosen();
  }

  async function chooseTemplate(slug: string) {
    const saved = await run(async () =>
      unwrap(await api.POST("/api/v1/training/schedule/from-template", { body: { slug } })),
    );
    if (saved) onChosen();
  }

  return (
    <>
      <PageHeader title={t("plan.choose_title")} subtitle={t("plan.choose_subtitle")} />
      <div className="stack">
        {first}
        {hasSchedule && <Banner tone="warn">{t("plan.replaces_current")}</Banner>}
        {error?.code === "answer_questions_first" ? (
          <Banner tone="warn">
            {t("errors.answer_questions_first")} <Link href="/start">{t("plan.answer_now")}</Link>
          </Banner>
        ) : (
          <FormError error={error} />
        )}
        <Card className="stack">
          <h2>{t("plan.suggest_title")}</h2>
          <p className="muted">{t("plan.suggest_body")}</p>
          <div>
            <Button variant="primary" disabled={isBusy} onClick={() => void suggest()}>
              {t("plan.suggest")}
            </Button>
          </div>
        </Card>
        <section className="stack" aria-labelledby="ready-made">
          <h2 id="ready-made">{t("plan.ready_made")}</h2>
          <StateView
            loadable={templates}
            isEmpty={(list) => list.length === 0}
            empty={<p className="muted">{t("plan.no_templates")}</p>}
          >
            {(list) => (
              <ul className={styles.templates}>
                {list.map((template) => (
                  <li key={template.slug}>
                    <Card className="stack">
                      <h3>{template.name}</h3>
                      <p className="muted">{template.description}</p>
                      <p className="small">{template.days.map((day) => day.name).join(" · ")}</p>
                      <div>
                        <Button
                          disabled={isBusy}
                          onClick={() => void chooseTemplate(template.slug)}
                        >
                          {t("plan.use_template")}
                        </Button>
                      </div>
                    </Card>
                  </li>
                ))}
              </ul>
            )}
          </StateView>
        </section>
        <Card className="stack">
          <h2>{t("plan.own_title")}</h2>
          <p className="muted">{t("plan.own_body")}</p>
          <div>
            <ButtonLink href="/plan/edit?new=1">{t("plan.build_own")}</ButtonLink>
          </div>
        </Card>
        {onCancel && (
          <div>
            <Button variant="ghost" onClick={onCancel}>
              {t("common.cancel")}
            </Button>
          </div>
        )}
      </div>
    </>
  );
}
