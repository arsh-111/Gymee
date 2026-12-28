"use client";

import { useRouter } from "next/navigation";
import Link from "next/link";
import type { components } from "@gymee/api-client";
import { api, unwrap } from "@/lib/api";
import { formatDate, formatDuration, formatTime } from "@/lib/dates";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { gramsToKg } from "@/lib/weights";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { PageHeader } from "@/components/ui/page-header";
import { FormError, StateView } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";
import { AssignForm } from "./assign-form";
import { TraineeDietCard } from "./diet";
import { TrainerFeeCard } from "./training-fee";
import { type Assignment, progressText, targetsText } from "./labels";
import styles from "./trainers.module.css";

type View = components["schemas"]["TraineeView"];
type Shared = components["schemas"]["SharedOverview"];
type Attendance = components["schemas"]["TraineeAttendance"];

/** `/trainer/trainees/view?id=` (TRN-6 Release 1 part, TRN-10 to TRN-12): one trainee.
 * Before the member accepts, only the name shows (Part A). */
export function TraineeDetail({ engagementId }: { engagementId: string }) {
  const path = { params: { path: { engagement_id: engagementId } } };
  const view = useApi(
    async () => unwrap(await api.GET("/api/v1/engagements/{engagement_id}", path)),
    [engagementId],
  );
  return (
    <StateView loadable={view}>
      {(data) =>
        data.engagement.status === "active" ? (
          <ActiveTrainee view={data} onChanged={view.reload} />
        ) : (
          <>
            <PageHeader title={t("trainer.waiting_title", { name: data.member_name })} />
            <Card>
              <p>{t("trainer.waiting_body", { name: data.member_name })}</p>
            </Card>
          </>
        )
      }
    </StateView>
  );
}

function ActiveTrainee({ view, onChanged }: { view: View; onChanged: () => void }) {
  const router = useRouter();
  const { error, run } = useFormAction();
  const name = view.member_name;
  const engagementId = view.engagement.id;

  async function end() {
    if (!window.confirm(t("trainer.confirm_end", { name }))) return;
    const done = await run(async () =>
      unwrap(
        await api.POST("/api/v1/engagements/{engagement_id}/end", {
          params: { path: { engagement_id: engagementId } },
        }),
      ),
    );
    if (done) router.replace("/trainer");
  }

  async function remove(item: Assignment) {
    const done = await run(async () =>
      unwrap(
        await api.DELETE("/api/v1/assignments/{assignment_id}", {
          params: { path: { assignment_id: item.id } },
        }),
      ),
    );
    if (done !== undefined) onChanged();
  }

  return (
    <>
      <PageHeader
        title={name}
        subtitle={view.assignments ? progressText(view.assignments.progress) : undefined}
        action={
          <Button variant="danger" onClick={() => void end()}>
            {t("trainer.end", { name })}
          </Button>
        }
      />
      <div className="stack">
        <FormError error={error} />
        <Card className="stack">
          <h2>{t("trainer.items_title")}</h2>
          {!view.assignments?.items.length ? (
            <p className="muted">{t("trainer.no_items")}</p>
          ) : (
            <ul className={styles.list}>
              {view.assignments.items.map((item) => (
                <li key={item.id} className={styles.row}>
                  <span className={styles.rowMain}>
                    <span>
                      <span className={`${styles.chip} ${styles[item.state]}`}>
                        {t(`coaching.state_${item.state}`)}
                      </span>{" "}
                      {item.exercise ? (
                        <Link href={`/exercises/view?slug=${item.exercise}`}>
                          {item.exercise_name}
                        </Link>
                      ) : (
                        item.title
                      )}
                    </span>
                    <span className="muted small">
                      {formatDate(item.due_on)}
                      {item.exercise && ` · ${targetsText(item)}`}
                      {item.note && ` · ${item.note}`}
                    </span>
                    {item.comment && (
                      <span className="small">
                        {t("trainer.comment", { comment: item.comment })}
                      </span>
                    )}
                  </span>
                  {item.state !== "done" && (
                    <Button variant="ghost" onClick={() => void remove(item)}>
                      {t("trainer.remove")}
                    </Button>
                  )}
                </li>
              ))}
            </ul>
          )}
        </Card>
        <AssignForm engagementId={engagementId} name={name} onAssigned={onChanged} />
        {view.fees && <TrainerFeeCard fee={view.fees} name={name} onChanged={onChanged} />}
        {view.diet && (
          <TraineeDietCard
            engagementId={engagementId}
            name={name}
            diet={view.diet}
            onSaved={onChanged}
          />
        )}
        {view.attendance && <AttendanceCard attendance={view.attendance} />}
        <SharedCard name={name} shared={view.shared} />
      </div>
    </>
  );
}

function AttendanceCard({ attendance }: { attendance: Attendance }) {
  const rate = attendance.productivity;
  return (
    <Card className="stack">
      <h2>{t("trainer.attendance_title")}</h2>
      <p>
        {rate.percent === null
          ? t("trainer.attendance_early")
          : t("trainer.attendance_rate", { visited: rate.visited_days, open: rate.open_days })}
      </p>
      {attendance.visits.length === 0 ? (
        <p className="muted">{t("trainer.no_visits")}</p>
      ) : (
        <ul className={styles.list}>
          {attendance.visits.slice(0, 10).map((visit) => (
            <li key={visit.started_at} className={styles.row}>
              <span>{formatDate(visit.visit_on)}</span>
              <span className="muted small">
                {formatTime(visit.started_at)}
                {visit.ended_at && ` – ${formatTime(visit.ended_at)}`}
                {visit.minutes !== null && ` · ${formatDuration(visit.minutes)}`}
              </span>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}

/** USR-14: only what the person shares; the rest is not even sent. */
function SharedCard({ name, shared }: { name: string; shared: Shared | null }) {
  const isEmpty = !shared || (!shared.schedule && !shared.measurements && !shared.profile);
  if (isEmpty) {
    return (
      <Card>
        <p className="muted">{t("trainer.shares_nothing", { name })}</p>
      </Card>
    );
  }
  const latest = shared.measurements?.filter((m) => m.weight_g).at(-1);
  return (
    <Card className="stack">
      <h2>{t("trainer.shared_title", { name })}</h2>
      {shared.stats && (
        <p>
          {t("trainer.stats_line", {
            week_done: shared.stats.week.done,
            week_planned: shared.stats.week.planned,
            month_done: shared.stats.month.done,
            month_planned: shared.stats.month.planned,
            streak: shared.stats.streak_weeks,
          })}
        </p>
      )}
      {shared.schedule && (
        <div className="stack">
          <h3>{t("trainer.schedule_title", { name: shared.schedule.name })}</h3>
          <ul className={styles.list}>
            {shared.schedule.days.map((day, index) => (
              <li key={`${day.name}-${index}`} className={styles.row}>
                <strong>{day.name}</strong>
                <span className="muted small">
                  {day.items.map((item) => item.name).join(", ") || t("plan.rest_day")}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
      {shared.measurements && (
        <div>
          <h3>{t("trainer.measurements_title")}</h3>
          <p className="muted">
            {latest?.weight_g
              ? t("trainer.latest_weight", {
                  kg: gramsToKg(latest.weight_g),
                  date: formatDate(latest.measured_on),
                })
              : t("trainer.no_measurements")}
          </p>
        </div>
      )}
      {shared.profile && (
        <div>
          <h3>{t("trainer.profile_title")}</h3>
          <p className="muted">
            {t("trainer.profile_line", {
              goal: t(`questions.goal_${shared.profile.goal}`),
              experience: t(`questions.experience_${shared.profile.experience}`),
              days: shared.profile.days_per_week,
            })}
          </p>
          {shared.profile.conditions.length > 0 && (
            <p className="muted">
              {t("trainer.conditions", {
                conditions: shared.profile.conditions
                  .map((c) => t(`questions.condition_${c}`))
                  .join(", "),
              })}
            </p>
          )}
          {shared.profile.needs_doctor && <p>{t("trainer.see_doctor")}</p>}
        </div>
      )}
    </Card>
  );
}
