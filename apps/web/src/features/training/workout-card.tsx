import type { components } from "@gymee/api-client";
import { setsText } from "@/lib/exercise-labels";
import { t } from "@/lib/i18n";
import { Card } from "@/components/ui/card";
import { ExerciseSwipe } from "@/components/ui/exercise-swipe";
import { estimateMinutes } from "./schedule-math";
import styles from "./training.module.css";

type Day = Pick<components["schemas"]["ScheduleDayOut"], "name"> & {
  items: Pick<
    components["schemas"]["ScheduleItemOut"],
    "exercise" | "name" | "sets" | "reps" | "seconds" | "rest_s"
  >[];
};

/** The next workout: its exercises to swipe through, this week's count, and the way to
 * start (`action`). Only draws what it is given, so the public home page can show it. */
export function WorkoutCard({
  day,
  week,
  action,
  isPreview = false,
}: {
  day: Day;
  week?: { done: number; planned: number };
  action: React.ReactNode;
  isPreview?: boolean;
}) {
  return (
    <Card className="stack">
      <div>
        <h2 className={styles.cardTitle}>{t("today.next", { name: day.name })}</h2>
        <p className={`muted ${styles.cardLine}`}>
          {t("plan.day_summary", { count: day.items.length, minutes: estimateMinutes(day.items) })}
        </p>
      </div>
      <ExerciseSwipe
        label={t("today.exercises")}
        isPreview={isPreview}
        exercises={day.items.map((item) => ({
          slug: item.exercise,
          name: item.name,
          detail: setsText(item),
        }))}
      />
      {week && <WeekProgress {...week} />}
      {action}
    </Card>
  );
}

/** "This week: 2 of 3 workouts", with a segment filled for each one done. */
export function WeekProgress({ done, planned }: { done: number; planned: number }) {
  return (
    <div>
      <p className={styles.cardLine}>{t("today.this_week", { done, planned })}</p>
      {planned > 0 && (
        <span className={styles.segments} aria-hidden="true">
          {Array.from({ length: planned }, (_, index) => (
            <span key={index} className={index < done ? styles.segmentDone : styles.segment} />
          ))}
        </span>
      )}
    </div>
  );
}
