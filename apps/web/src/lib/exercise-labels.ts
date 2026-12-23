/** Names for library values (body parts, muscles, equipment, levels), shared by the
 * exercise, training and review screens. The values come from the API's schema. */
import { t } from "@/lib/i18n";

export const BODY_PARTS = ["chest", "back", "shoulders", "arms", "legs", "core", "cardio"] as const;
export const LIBRARY_EQUIPMENT = [
  "bodyweight",
  "dumbbell",
  "barbell",
  "kettlebell",
  "cable",
  "machine",
  "bench",
  "pullup_bar",
  "box",
  "mat",
] as const;

export const bodyPartLabel = (part: string) => t(`library.body_${part}`);
export const muscleLabel = (muscle: string) => t(`library.muscle_${muscle}`);
export const equipmentLabel = (kind: string) => t(`library.equipment_${kind}`);
export const levelLabel = (level: string) => t(`library.level_${level}`);

/** "3 × 10" or "3 × 30 s": a planned exercise in a few characters. */
export function setsText(item: {
  sets: number;
  reps?: number | null;
  seconds?: number | null;
}): string {
  return item.seconds
    ? t("library.sets_seconds", { sets: item.sets, seconds: item.seconds })
    : t("library.sets_reps", { sets: item.sets, reps: item.reps ?? 0 });
}
