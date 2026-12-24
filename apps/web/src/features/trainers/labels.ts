/** Words and shapes shared by the trainer screens (owner, trainer and member sides). */
import type { components } from "@gymee/api-client";
import { t } from "@/lib/i18n";
import { gramsToKg } from "@/lib/weights";

export type Assignment = components["schemas"]["AssignmentOut"];
export type Progress = components["schemas"]["Progress"];
export type TrainerPublic = components["schemas"]["TrainerPublic"];
export type Share = "training" | "measurements" | "health" | "diet";

export const SHARES: Share[] = ["training", "measurements", "health", "diet"];
// USR-14: health stays private unless the person ticks it.
export const DEFAULT_SHARES: Share[] = ["training", "measurements"];
export const WEEKDAYS = [0, 1, 2, 3, 4, 5, 6] as const;

/** "3 × 12 · 8 kg": an exercise's targets in a few characters. */
export function targetsText(item: {
  sets?: number | null;
  reps?: number | null;
  seconds?: number | null;
  weight_g?: number | null;
}): string {
  const sets = item.sets ?? 1;
  const parts = [
    item.seconds
      ? t("library.sets_seconds", { sets, seconds: item.seconds })
      : t("library.sets_reps", { sets, reps: item.reps ?? 0 }),
  ];
  if (item.weight_g) parts.push(t("coaching.kg", { kg: gramsToKg(item.weight_g) }));
  return parts.join(" · ");
}

export const progressText = (progress: Progress) => t("trainer.progress", progress);

export const weekdayLabel = (weekday: number) => t(`settings.weekday_${weekday}`);

/** TRN-4: "Monthly" or "Every 3 months". */
export function periodText(months: number): string {
  return months === 1
    ? t("trainer_fees.monthly")
    : t("trainer_fees.every_months", { count: months });
}
